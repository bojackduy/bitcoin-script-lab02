# Kết quả phụ lục HTLC — Bitcoin Core 29.0, regtest cục bộ

Hai UTXO độc lập, mỗi khoản 100.000 sat, khóa bằng cùng redeem script và cùng mốc hoàn.
Mỗi giao dịch chi tiêu trả 99.000 sat; phí đặt cố định là 1.000 sat.

| Kiểm tra | Kết quả |
|---|---|
| Bob + bí mật sai | Bị từ chối bởi `OP_EQUALVERIFY`. |
| Alice + bí mật đúng nhưng khóa ký sai | Bị từ chối bởi `OP_CHECKSIG`. |
| Alice hoàn tiền trước hạn | Bị từ chối bởi `non-final`. |
| Bob + bí mật đúng + chữ ký Bob | Được chấp nhận và xác nhận trong block. |
| Alice + chữ ký Alice sau hạn | Được chấp nhận và xác nhận trong block. |

| Nhánh | TXID |
|---|---|
| Bob claim | `51c9d3d3cba32d4f7c7c731bf12ed807070d241382b2f7cf52657e834a9a3739` |
| Alice refund | `cb2ba357c8451b05f0c2b12db431031cd7a20b82f09b06127ca1d8de9065b7d4` |

Đây là TXID chỉ tồn tại trong regtest của container, không phải Bitcoin Testnet4 hoặc mainnet.
