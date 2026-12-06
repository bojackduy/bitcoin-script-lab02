# Phụ lục Lab 02 — Bitcoin HTLC

## Căn cứ và phạm vi (06/12/2026)

- [Lab 02 trên Moodle](https://courses.fit.hcmus.edu.vn/mod/assign/view.php?id=130377) chỉ đính kèm một PDF, giống bản đã tải. Các mục 4–6 yêu cầu P2PKH, multisig 2-of-2 và báo cáo. Phần giới thiệu nhắc `OP_CHECKLOCKTIMEVERIFY`; không có mục triển khai HTLC. Hạn Moodle: **23:00 ngày 06/12/2026**.
- [Trang khóa học](https://courses.fit.hcmus.edu.vn/course/view.php?id=4789) chưa hiển thị Lab 2.5. [Diễn đàn thông báo](https://courses.fit.hcmus.edu.vn/mod/forum/view.php?id=126854) không có thông báo liên quan; [Lab 03](https://courses.fit.hcmus.edu.vn/mod/assign/view.php?id=130408) là Speedrun Ethereum. Trao đổi của nhóm là nguồn duy nhất hiện có cho yêu cầu BTC ↔ ETH và bán file số.

## Demo chạy được

Cài dependencies theo [README](README.md), bật Docker, rồi chạy trong `Code/`:

```sh
python demo_htlc_regtest.py
```

Script dùng Bitcoin Core 29.0 trong container regtest riêng. Node tạo hai khoản 100.000 sat thử, khóa bằng cùng một P2SH redeem script:

| Nhánh | Điều kiện |
|---|---|
| Bob nhận (claim) | SHA-256 của bí mật khớp hash công khai **và** chữ ký là của Bob. |
| Alice hoàn tiền (refund) | Giao dịch đáp ứng mốc chiều cao qua `OP_CHECKLOCKTIMEVERIFY` **và** chữ ký là của Alice. |

Hai khoản độc lập giúp thử cả hai nhánh: một UTXO không thể vừa claim vừa refund. Mốc hoàn tiền mở thêm quyền cho Alice; nó không tự disable nhánh nhận. Nếu khoản tiền vẫn chưa tiêu sau mốc, giao dịch hợp lệ nào tiêu nó trước sẽ thắng.

### Kết quả đã kiểm tra trên node

- Bí mật sai: bị từ chối tại `OP_EQUALVERIFY`.
- Bí mật đúng nhưng dùng khóa Alice để nhận: bị từ chối khi kiểm chữ ký.
- Alice hoàn tiền trước hạn: bị từ chối với `non-final`.
- Bob nhận thành công, giao dịch đã vào block: `3eacd72a60213296e4609418d37da14f00fea247afe648e12a96da5af48ab78e`.
- Alice hoàn thành công sau hạn, giao dịch đã vào block: `54d37fee4e48e7b6eac583717afa6638968693fca2e2d6526c014e0012057b6d`.

Các TXID thuộc regtest cục bộ. Chương trình không dùng khóa của nhóm và không gửi gì lên Testnet4.

## Phần có thể dùng lại cho Lab 2.5

**Đổi BTC lấy ETH:** Alice tạo bí mật, công bố hash rồi khóa BTC cho Bob với hạn dài. Bob khóa ETH cho Alice theo cùng hash với hạn ngắn hơn. Alice nhận ETH và tiết lộ bí mật; Bob lấy bí mật từ giao dịch Ethereum để nhận BTC. Hai bên phải kiểm tra khoản khóa và chờ xác nhận trước khi tiếp tục. Hạn dài hơn tạo khoảng đệm cho Bob; không thể so trực tiếp số block giữa hai mạng.

**Bán file số:** Một hướng là gửi file mã hóa ngoài chuỗi, rồi dùng giao dịch thanh toán để tiết lộ bí mật phục vụ giải mã. HTLC chỉ chứng minh bí mật khớp hash. Nó không chứng minh ciphertext giải mã thành đúng file đã hứa; cần yêu cầu đề bài để biết có phải giải quyết việc đó hay không.

Tham khảo: [BIP 16 — P2SH](https://bips.dev/16/) và [BIP 65 — OP_CHECKLOCKTIMEVERIFY](https://bips.dev/65/).
