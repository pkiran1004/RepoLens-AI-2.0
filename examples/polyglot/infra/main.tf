resource "aws_s3_bucket" "orders" {
  bucket = "example-orders"
}
variable "region" { type = string }
