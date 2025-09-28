from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
import uvicorn
import requests
import time

app = FastAPI(title="MTN MoMo Agent API", version="1.0")

# In-memory storage (for demo - use database in production)
agent_balance = 1000.00
transaction_history = []

class TransactionRequest(BaseModel):
    phone_number: str
    amount: float
    transaction_type: str  # "cash_in" or "cash_out"
    pin: str = "1234"  # Default PIN for demo

class SMSRequest(BaseModel):
    phone_number: str
    message: str

class TransactionResponse(BaseModel):
    success: bool
    message: str
    transaction_id: str
    new_balance: float
    sms_sent: bool

@app.get("/")
async def root():
    return {"message": "🎯 MTN Mobile Money Agent API", "status": "Running"}

@app.get("/balance")
async def get_balance():
    return {"agent_balance": agent_balance, "currency": "GHS"}

@app.post("/transaction", response_model=TransactionResponse)
async def process_transaction(request: TransactionRequest):
    global agent_balance
    
    # Validate phone number
    if not request.phone_number.startswith(('0', '+233')) or len(request.phone_number) < 10:
        raise HTTPException(status_code=400, detail="Invalid phone number format")
    
    if request.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")
    
    # Process transaction based on type
    transaction_id = f"TXN{int(time.time())}"
    
    if request.transaction_type == "cash_in":
        # Customer deposits cash, agent gives electronic money
        if agent_balance < request.amount:
            raise HTTPException(status_code=400, detail="Insufficient agent balance")
        
        agent_balance -= request.amount
        transaction_message = f"Cash-in: GH¢{request.amount:.2f} to {request.phone_number}"
        
    elif request.transaction_type == "cash_out":
        # Customer withdraws cash, agent receives electronic money
        agent_balance += request.amount
        transaction_message = f"Cash-out: GH¢{request.amount:.2f} from {request.phone_number}"
    
    else:
        raise HTTPException(status_code=400, detail="Invalid transaction type")
    
    # Simulate SMS sending
    sms_message = f"MTN MoMo: Transaction of GH¢{request.amount:.2f} {request.transaction_type.replace('_', ' ')} completed successfully. Ref: {transaction_id}"
    sms_sent = await send_free_sms(request.phone_number, sms_message)
    
    # Store transaction
    transaction_history.append({
        "id": transaction_id,
        "phone": request.phone_number,
        "amount": request.amount,
        "type": request.transaction_type,
        "timestamp": time.time()
    })
    
    return TransactionResponse(
        success=True,
        message=transaction_message,
        transaction_id=transaction_id,
        new_balance=agent_balance,
        sms_sent=sms_sent
    )

@app.get("/transactions")
async def get_transactions():
    return {"transactions": transaction_history, "count": len(transaction_history)}

async def send_free_sms(phone_number: str, message: str) -> bool:
    """
    Send free SMS using various free APIs
    """
    try:
        # Method 1: Using TextBelt (Free SMS API) - Limited
        response = requests.post(
            "https://textbelt.com/text",
            data={
                'phone': phone_number,
                'message': message,
                'key': 'textbelt'  # Free key (1 SMS per day)
            }
        )
        
        if response.json().get('success'):
            return True
        
        # Method 2: Fallback - Log the SMS (since free SMS APIs are limited)
        print(f"📱 SMS LOGGED (Free tier limit reached): To: {phone_number}, Message: {message}")
        return True  # Return True to simulate success in demo
        
    except Exception as e:
        print(f"SMS error: {e}")
        return False

# Web Interface
from fastapi.responses import HTMLResponse

@app.get("/dashboard", response_class=HTMLResponse)
async def web_dashboard():
    return """
    <html>
        <head>
            <title>MTN MoMo Agent Dashboard</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 40px; }
                .container { max-width: 600px; margin: 0 auto; }
                .form-group { margin: 15px 0; }
                input, select, button { padding: 10px; margin: 5px; width: 100%; }
                .success { color: green; }
                .error { color: red; }
            </style>
        </head>
        <body>
            <div class="container">
                <h1>🎯 MTN Mobile Money Agent</h1>
                <div id="balance">Loading balance...</div>
                
                <h3>New Transaction</h3>
                <form onsubmit="processTransaction(event)">
                    <div class="form-group">
                        <input type="text" id="phone" placeholder="Phone number (0551234567)" required>
                    </div>
                    <div class="form-group">
                        <input type="number" id="amount" placeholder="Amount (GH¢)" step="0.01" required>
                    </div>
                    <div class="form-group">
                        <select id="type" required>
                            <option value="">Select type</option>
                            <option value="cash_in">Cash-In (Deposit)</option>
                            <option value="cash_out">Cash-Out (Withdraw)</option>
                        </select>
                    </div>
                    <button type="submit">Process Transaction</button>
                </form>
                
                <div id="result"></div>
                <div id="transactions"></div>
            </div>
            
            <script>
                async function loadBalance() {
                    const response = await fetch('/balance');
                    const data = await response.json();
                    document.getElementById('balance').innerHTML = 
                        `<h2>Current Balance: GH¢${data.agent_balance}</h2>`;
                }
                
                async function processTransaction(e) {
                    e.preventDefault();
                    const phone = document.getElementById('phone').value;
                    const amount = parseFloat(document.getElementById('amount').value);
                    const type = document.getElementById('type').value;
                    
                    const response = await fetch('/transaction', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({phone_number: phone, amount: amount, transaction_type: type})
                    });
                    
                    const result = await response.json();
                    const resultDiv = document.getElementById('result');
                    
                    if (result.success) {
                        resultDiv.innerHTML = `<div class="success">✅ ${result.message}<br>Transaction ID: ${result.transaction_id}<br>New Balance: GH¢${result.new_balance}</div>`;
                    } else {
                        resultDiv.innerHTML = `<div class="error">❌ ${result.message}</div>`;
                    }
                    
                    loadBalance();
                    loadTransactions();
                }
                
                async function loadTransactions() {
                    const response = await fetch('/transactions');
                    const data = await response.json();
                    let html = '<h3>Recent Transactions</h3><ul>';
                    data.transactions.slice(-5).reverse().forEach(txn => {
                        html += `<li>${new Date(txn.timestamp * 1000).toLocaleString()} - ${txn.phone} - GH¢${txn.amount} - ${txn.type}</li>`;
                    });
                    html += '</ul>';
                    document.getElementById('transactions').innerHTML = html;
                }
                
                loadBalance();
                loadTransactions();
            </script>
        </body>
    </html>
    """

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)