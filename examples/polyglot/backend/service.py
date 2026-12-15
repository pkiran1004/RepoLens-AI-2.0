class Pricing:
    def apply(self, amount, discount=0):
        if amount < 0:
            raise ValueError('invalid')
        return amount - discount

def total(quantity: int) -> int:
    if quantity < 1:
        return 0
    return quantity * 10
