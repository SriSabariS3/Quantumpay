import base64, hashlib, hmac, json, os, secrets, sqlite3, time, urllib.request
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from qkd import run_bb84

KEY = os.getenv("RAZORPAY_KEY_ID", "")
SECRET = os.getenv("RAZORPAY_KEY_SECRET", "")
if not KEY.startswith("rzp_test_") or not SECRET:
    raise RuntimeError("Set Razorpay TEST keys (rzp_test_...). See README.md")

HERE = Path(__file__).parent
app = FastAPI(title="QuantumPay")
otps, sessions = {}, {}

@contextmanager
def db():
    c = sqlite3.connect(HERE / "quantumpay.db", timeout=10)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()

with db() as c:
    c.execute("""CREATE TABLE IF NOT EXISTS txns(id INTEGER PRIMARY KEY,mobile TEXT,
        recipient TEXT,account TEXT,paise INTEGER,purpose TEXT,status TEXT,qber REAL,
        order_id TEXT,payment_id TEXT,at REAL)""")

class Mobile(BaseModel):
    mobile: str = Field(pattern=r"^[6-9]\d{9}$")
class Verify(Mobile):
    otp: str
class Transfer(BaseModel):
    recipient: str = Field(min_length=2, max_length=50)
    account: str = Field(min_length=5, max_length=50)  # UPI ID or mobile
    amount: Decimal = Field(ge=1, le=100000, decimal_places=2)
    purpose: str = Field(min_length=2, max_length=80)
    eavesdrop: bool = False
class Confirm(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str

def auth(authorization: str = Header(default="")):
    s = sessions.get(authorization.removeprefix("Bearer "))
    if not s or s[1] < time.time():
        raise HTTPException(401, "Please log in again.")
    return s[0]

def sign(secret: bytes, message: str):
    return hmac.new(secret, message.encode(), hashlib.sha256).hexdigest()

@app.get("/")
def home():
    return FileResponse(HERE / "index.html")

@app.post("/api/otp")
def send_otp(m: Mobile):
    old = otps.get(m.mobile)
    if old and time.time() - old[1] < 30:
        raise HTTPException(429, "Wait 30 seconds and try again.")
    code = f"{secrets.randbelow(10**6):06d}"
    otps[m.mobile] = [code, time.time(), 0]
    print(f"\n*** OTP for {m.mobile}: {code} ***\n", flush=True)
    return {}

@app.post("/api/verify")
def verify(v: Verify):
    o = otps.get(v.mobile)
    if not o or time.time() - o[1] > 300 or o[2] >= 5:
        raise HTTPException(400, "OTP expired. Request a new one.")
    o[2] += 1
    if not hmac.compare_digest(o[0].encode(), v.otp.encode()):
        raise HTTPException(400, "Wrong OTP.")
    del otps[v.mobile]
    token = secrets.token_urlsafe(32)
    sessions[token] = (v.mobile, time.time() + 1800)
    return {"token": token}

def razorpay_order(paise):
    req = urllib.request.Request("https://api.razorpay.com/v1/orders",
        json.dumps({"amount": paise, "currency": "INR"}).encode(),
        {"Content-Type": "application/json",
         "Authorization": "Basic " + base64.b64encode(f"{KEY}:{SECRET}".encode()).decode()})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.load(r)["id"]
    except OSError:
        raise HTTPException(502, "Razorpay request failed. Check keys and internet.")

@app.post("/api/transfer")
def transfer(t: Transfer, m: str = Depends(auth)):
    q = run_bb84(eavesdrop=t.eavesdrop)
    paise = int(t.amount * 100)
    secure = q.secure and hmac.compare_digest(q.alice_key, q.bob_key)
    if secure:  # sender tags the details, receiver checks with its own key
        details = json.dumps([m, t.recipient, t.account, paise, t.purpose])
        secure = hmac.compare_digest(sign(q.alice_key, details), sign(q.bob_key, details))
    order_id = razorpay_order(paise) if secure else ""
    with db() as c:
        c.execute("""INSERT INTO txns(mobile,recipient,account,paise,purpose,status,qber,
            order_id,payment_id,at) VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (m, t.recipient, t.account, paise, t.purpose,
             "Pending" if secure else "Insecure", q.qber, order_id, "", time.time()))
    if not secure:
        raise HTTPException(409, f"INSECURE: {q.qber:.1%} quantum errors. Transaction blocked.")
    return {"key": KEY, "order_id": order_id, "amount": paise, "mobile": m, "qber": q.qber}

@app.post("/api/confirm")
def confirm(p: Confirm, m: str = Depends(auth)):
    good = sign(SECRET.encode(), f"{p.razorpay_order_id}|{p.razorpay_payment_id}")
    if not hmac.compare_digest(good.encode(), p.razorpay_signature.encode()):
        raise HTTPException(400, "Payment signature is invalid.")
    with db() as c:
        done = c.execute("""UPDATE txns SET status='Success',payment_id=?
            WHERE order_id=? AND mobile=? AND status='Pending'""",
            (p.razorpay_payment_id, p.razorpay_order_id, m))
        if done.rowcount != 1:
            raise HTTPException(404, "No pending transaction for this order.")
    return {}

class UpiSim(BaseModel):
    order_id: str
    vpa: str

@app.post("/api/upi-sim")
def upi_sim(p: UpiSim, m: str = Depends(auth)):
    results = {"success@razorpay": "Success (UPI sim)", "failure@razorpay": "Failed (UPI sim)"}
    status = results.get(p.vpa.strip().lower())
    if not status:
        raise HTTPException(422, "Use success@razorpay or failure@razorpay.")
    ref = "sim_" + secrets.token_hex(6)
    with db() as c:
        done = c.execute("""UPDATE txns SET status=?,payment_id=?
            WHERE order_id=? AND mobile=? AND status='Pending'""", (status, ref, p.order_id, m))
        if done.rowcount != 1:
            raise HTTPException(404, "Start a new payment.")
    return {"ok": status.startswith("Success"), "ref": ref}

@app.get("/api/history")
def history(m: str = Depends(auth)):
    with db() as c:
        rows = c.execute("SELECT * FROM txns WHERE mobile=? ORDER BY id DESC LIMIT 50", (m,))
        return [dict(r) for r in rows]