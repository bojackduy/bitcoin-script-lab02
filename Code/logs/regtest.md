# Bằng chứng kiểm chứng — Bitcoin Core 29.0, regtest cục bộ

Ngày 05/12/2026. Mã giao dịch dưới đây thuộc chuỗi thử cục bộ, không tra được trên explorer Testnet4.

| Bước | Output | Giá trị | Phí |
|---|---|---:|---:|
| Ví của node nạp vào P2PKH | `245bbc4a8c6c8b6922059d6ba67269bc38806af8ad0b415b3dc59095e93c3e61:0` | 100.000 sat | — |
| Task 1 tiêu output trên để tạo P2SH | `7ea85095c40a67d99a48e541e98362014062931216b4a133f12475861b607a3b:0` | 99.616 sat | 384 sat |
| Task 2 tiêu output P2SH để trả về P2PKH | `29b6ed132d1dce5eb14130de71fb4acb5d906781db1e0339f0846357d253deb0:0` | 99.008 sat | 608 sat |

- Hai script được chạy ở chế độ thử trước: kiểm tra script thành công và không broadcast. Chạy lại với `--broadcast`: adapter kiểm chứng dùng `testmempoolaccept` và `sendrawtransaction` tới node regtest thay cho API Testnet4.
- Sau mỗi giao dịch, node tạo một block. `getrawtransaction` xác nhận input trỏ đúng output trước; `gettxout` xác nhận output trước đã bị tiêu và output sau tồn tại.
- Thiếu một chữ ký: node trả `mandatory-script-verify-flag-failed (Operation not valid with the current stack size)`.
- Đảo chữ ký: node trả `mandatory-script-verify-flag-failed (Script evaluated without error but finished with a false/empty top stack element)`.
