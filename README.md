# QuantumPay (simulation)

    QuantumPay/
      app.py            OTP login, transfers, Razorpay, database
      qkd.py            BB84 key distribution simulated with Qiskit
      index.html        Login and dashboard
      test_qkd.py       Key match and interception tests
      requirements.txt

Flow: transfer request -> BB84 keys -> match and error check -> (fail: "Insecure", blocked)
-> Razorpay test order -> checkout -> signature check -> "Success"

## Setup (Windows PowerShell, Python 3.10+)
    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt
    pytest -q
    $env:RAZORPAY_KEY_ID="rzp_test_yourkey"
    $env:RAZORPAY_KEY_SECRET="yoursecret"
    uvicorn app:app --reload
Mac/Linux: use `source venv/bin/activate` and `export NAME=value`.
Get test keys from the Razorpay dashboard in Test Mode. Open http://127.0.0.1:8000.

## Stored data
Mobile number, recipient, amount, purpose, status, error rate and Razorpay IDs.
No card numbers, CVV or PINs.

## Limits
- QKD is simulated in one process and does not protect the internet connection.
- The recipient is only recorded; Razorpay test mode does not pay them.
- OTPs print in the terminal; logins reset when the server restarts.
