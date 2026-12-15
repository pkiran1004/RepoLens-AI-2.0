import os
from .service import total
from fastapi import FastAPI
app = FastAPI()
@app.get('/orders/{order_id}')
def order(order_id: int):
    return total(order_id)

def risky(value):
    return eval(value)
