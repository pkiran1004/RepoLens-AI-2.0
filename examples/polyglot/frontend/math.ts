export function amount(qty: number): number {
    if (qty < 0) { return 0; }
    return qty * 10;
}
