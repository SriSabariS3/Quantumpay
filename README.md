# QuantumPay (simulation)

    QuantumPay/
      app.py            OTP login, transfers, Razorpay, database
      qkd.py            BB84 key distribution simulated with Qiskit
      index.html        Login and dashboard
      test_qkd.py       Key match and interception tests
      requirements.txt

## Setup (Windows PowerShell, Python 3.10+)
    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt
    pytest -q
    $env:RAZORPAY_KEY_ID="rzp_test_yourkey"
    $env:RAZORPAY_KEY_SECRET="yoursecret"
    uvicorn app:app --reload
Mac/Linux: use `source venv/bin/activate` and `export NAME=value`.

Screenshorts:
<img width="917" height="902" alt="4_Pay_With_UPI_Or_Scan" src="https://github.com/user-attachments/assets/5938d343-054d-4e44-b3ff-b009f43621d7" />
<img width="915" height="916" alt="3_Payment_Successful" src="https://github.com/user-attachments/assets/bd9eea0a-1b8a-44fb-9df0-33e1067f3a23" />
<img width="912" height="903" alt="2_Transaction_Blocked_Simulated_Interception" src="https://github.com/user-attachments/assets/e79496ab-0cb0-40af-bfea-6ab949e577f3" />
<img width="933" height="903" alt="1_Login_Page" src="https://github.com/user-attachments/assets/7a158b3e-d298-41dc-961c-5fc6e5e9a6ea" />
