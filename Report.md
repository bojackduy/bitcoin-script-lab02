---
title: "Lab 02 — Bitcoin Script"
subtitle: "Blockchain và ứng dụng — P2PKH và multisig 2-of-2"
---

**Mã nhóm:** [Điền mã nhóm]
**Thành viên:** [Họ tên, MSSV và phần việc thực tế của từng thành viên]

# 1. Mục tiêu và cách tái hiện

Bài lab kiểm chứng hai điều kiện chi tiêu trong Bitcoin: P2PKH yêu cầu chữ ký của một khóa cụ thể; multisig 2-of-2 yêu cầu chữ ký hợp lệ từ cả hai khóa đã định trước. Cả hai bài dùng cùng mô hình giao dịch: một input tiêu output cũ, một output mới chuyển số tiền còn lại sau khi trừ phí.

Chương trình Python chạy trên máy người dùng. Nó sinh khóa, dựng và ký giao dịch, kiểm tra cục bộ, rồi có thể gửi giao dịch đã ký tới Bitcoin Testnet4 qua API mempool.space. Node diễn giải Bitcoin Script khi xác thực giao dịch. Node không chạy chương trình Python và không nhận khóa riêng.

| Thành phần | Vai trò |
|:--|:--|
| Bốn script Task 1/2 | Tạo địa chỉ và chi tiêu theo từng điều kiện |
| `common.py` | Quản lý dữ liệu khóa cục bộ, tra UTXO, lập output và phí, gọi API |
| `transactions.py` | Dựng input/output, tính dữ liệu cần ký, ký và kiểm tra script |
| `script_trace.py` | Minh họa các phần tử còn lại trên stack sau từng lệnh |
| `demo_attacks.py` | Kiểm thử với khóa và UTXO giả lập; không cần mạng ở chế độ mặc định |

README trong thư mục Code mô tả cách cài đặt và chạy. Các khóa riêng của lần thực nghiệm không nằm trong gói nộp. Người đọc có thể tạo bộ khóa riêng để tái hiện luồng.

# 2. Một giao dịch Bitcoin làm gì?

**UTXO** (unspent transaction output) là một output của giao dịch trước chưa được tiêu. Mỗi UTXO có giá trị theo satoshi và một điều kiện chi tiêu. Một input tham chiếu đến UTXO bằng mã giao dịch trước (`txid`) và vị trí output (`vout`). Input còn cung cấp dữ liệu để thỏa điều kiện của UTXO đó. Output mới có giá trị và điều kiện của lần chi tiêu kế tiếp.

Một input sử dụng toàn bộ giá trị của UTXO. Nếu chỉ muốn trả một phần, giao dịch tạo thêm output tiền thừa. Ví dụ: input 100.000 sat, trả 60.000 sat, trả lại 39.500 sat; 500 sat chênh lệch là phí. Phí không phải một output. Cấu hình mặc định gửi toàn bộ trừ phí vào một output; tùy chọn số tiền tạo thêm output tiền thừa.

| Giao dịch | Nguồn | Đích | Bằng chứng cần để tiêu nguồn |
|:--|:--|:--|:--|
| 1: Nạp tiền | Faucet Testnet4 | P2PKH | Faucet tự ký input của mình |
| 2: Task 1 chi tiêu | P2PKH | P2SH multisig | Chữ ký của khóa P2PKH và khóa công khai tương ứng |
| 3: Task 2 chi tiêu | P2SH multisig | P2PKH | Hai chữ ký và redeem script |

Giao dịch 2 vừa kiểm tra điều kiện một chữ ký của khoản cũ, vừa tạo khoản mới có điều kiện hai chữ ký. Bên gửi chưa cần hai chữ ký khi tạo khoản mới. Hai chữ ký chỉ cần khi giao dịch 3 tiêu khoản đó.

# 3. Task 1 — P2PKH

**Tạo điều kiện.** Sinh khóa riêng và suy ra khóa công khai. HASH160 là SHA-256 theo sau bởi RIPEMD-160. Địa chỉ P2PKH biểu diễn hash khóa công khai cùng thông tin định dạng mạng và checksum. Bên gửi dùng địa chỉ để dựng script khóa trong output (`scriptPubKey`).

**Chi tiêu.** Chọn một UTXO, xác định địa chỉ nhận và số tiền, sau đó dựng giao dịch. Khóa riêng ký `sighash`, tức hash mà Bitcoin tính từ giao dịch theo chế độ ký tương ứng. Bài lab dùng `SIGHASH_ALL`, nên đổi địa chỉ hoặc số tiền ở output sau khi ký sẽ làm chữ ký mất hiệu lực. Input mang chữ ký và khóa công khai (`scriptSig`).

| Node kiểm tra | Ý nghĩa |
|:--|:--|
| `OP_DUP` rồi `OP_HASH160` | Nhân đôi khóa công khai: một bản để băm, một bản để kiểm chữ ký. |
| `OP_EQUALVERIFY` | So hash mới tính với hash đã ghi trong output cũ. Sai thì dừng. |
| `OP_CHECKSIG` | Kiểm chữ ký ứng với khóa công khai và dữ liệu giao dịch. |

Một chữ ký đúng cho khóa của người khác không có ích vì hash không khớp. Biết khóa công khai của chủ cũng chưa đủ vì vẫn cần tạo chữ ký hợp lệ. Trong bài kiểm thử, sửa đích sau khi ký cũng bị từ chối.

# 4. Task 2 — Multisig 2-of-2 qua P2SH

**Tạo điều kiện.** Redeem script ghi hai khóa công khai và yêu cầu hai chữ ký. Địa chỉ P2SH biểu diễn hash của toàn bộ redeem script. Bên gửi chỉ cần địa chỉ; output khóa tiền với hash đó. Bên chi tiêu giữ redeem script chính xác, bao gồm thứ tự khóa.

**Chi tiêu.** Hai khóa riêng ký cùng một giao dịch theo redeem script. Input đưa phần tử rỗng `OP_0`, hai chữ ký theo thứ tự khóa, rồi redeem script. `OP_0` bù cho cách opcode multisig legacy lấy thêm một phần tử khỏi stack.

| Giai đoạn | Node hỏi gì? | Ví dụ bị từ chối |
|:--|:--|:--|
| Kiểm hash | Redeem script có đúng với hash đã khóa trong output cũ không? | Thay bằng script của hai khóa khác. |
| Chạy redeem script | Có đủ hai chữ ký hợp lệ theo đúng thứ tự khóa không? | Thiếu một chữ ký, lặp một khóa hoặc đảo thứ tự. |

Qua được bước kiểm hash chưa chứng minh được quyền chi tiêu. Hệ thống còn phải chạy redeem script và kiểm tra chữ ký. Cả hai khóa nằm trên một máy trong bản demo; đây là kiểm chứng luật 2-of-2, chưa mô phỏng hai người giữ khóa độc lập.

# 5. Kết quả kiểm chứng

Kiểm thử cục bộ dùng `VerifyScript` và bảng trace minh họa. Kết quả gồm hai trường hợp chi đúng được chấp nhận và mười trường hợp chi sai bị từ chối. Các nhóm lỗi gồm sai khóa, sai chữ ký, thay đổi đích, thiếu chữ ký, đảo chữ ký, thiếu phần tử rỗng và sai redeem script.

**Bitcoin Core 29.0, regtest cục bộ.** Một ví trên node nạp 100.000 sat thử nghiệm vào P2PKH. Hai script chi tiêu lần lượt gửi giao dịch đã ký tới node. Node chấp nhận cả hai, sau đó mỗi giao dịch được đưa vào một block. Kiểm tra RPC xác nhận rằng UTXO cũ đã bị tiêu và UTXO mới tồn tại. Bản thiếu một chữ ký và bản đảo thứ tự chữ ký đều bị `testmempoolaccept` từ chối trước khi phát.

| Bước trên regtest | Giá trị gửi | Phí |
|:--|--:|--:|
| Nạp vào P2PKH | 100.000 sat | Phí do ví nạp tiền chọn |
| Task 1: P2PKH sang P2SH | 99.616 sat | 384 sat |
| Task 2: P2SH về P2PKH | 99.008 sat | 608 sat |

Mã giao dịch regtest được lưu trong `Code/logs/regtest.md`. **Testnet4 công khai:** tại thời điểm kiểm tra, faucet còn yêu cầu người dùng xác thực và địa chỉ chưa nhận được UTXO. Do đó bảng trên là bằng chứng regtest; chưa có mã giao dịch Testnet4 để đối chiếu trên explorer.

**Phụ lục HTLC (mở rộng, không có trong task của PDF):** `Code/demo_htlc_regtest.py` dùng Bitcoin Core regtest kiểm tra nhánh Bob nhận bằng bí mật và chữ ký, cùng nhánh Alice hoàn sau chiều cao khóa. Node từ chối bí mật sai, sai người ký và hoàn trước hạn. Hai nhánh chạy trên hai khoản độc lập vì một UTXO chỉ tiêu được một lần. Lần kiểm thử mới nhất xác nhận cả hai giao dịch: claim `51c9d3d3cba32d4f7c7c731bf12ed807070d241382b2f7cf52657e834a9a3739`; refund `cb2ba357c8451b05f0c2b12db431031cd7a20b82f09b06127ca1d8de9065b7d`. Các mã này chỉ thuộc regtest cục bộ. Xem hướng dẫn và giới hạn trong `Code/HTLC.md`.

# 6. Phân tích, khó khăn và bài học

- **Dùng ở đâu?** P2PKH minh họa một ví cá nhân: một khóa có quyền chi. Multisig có thể dùng cho quỹ chung cần hai người duyệt. Nếu hai khóa độc lập, lộ một khóa chưa đủ để tiêu. Đổi lại, mất một khóa sẽ khiến tiền 2-of-2 không thể chi theo điều kiện đó. Mô hình 2-of-3 có thể chịu mất một khóa nhưng đổi quy tắc phê duyệt.
- **Script làm được gì?** Node có thể kiểm tra các điều kiện rõ ràng như chữ ký, hash và khóa thời gian. Ngôn ngữ nhỏ, dựa trên stack và không có vòng lặp tùy ý. Nó phù hợp để xác thực quyền chi tiêu; bản thân script không có bộ nhớ trạng thái bền vững như một hợp đồng Ethereum.
- **Hai lớp dữ liệu dễ nhầm.** Với P2PKH, dữ liệu ký dùng script khóa của khoản cũ. Với P2SH trong bài, dữ liệu ký dùng redeem script. Địa chỉ đích quyết định output mới. Việc tách ba vai trò này giúp tìm lỗi dễ hơn.
- **Điểm vướng khi triển khai.** Các hàm dựng, ký và gửi giao dịch trong đề là mã minh họa, không có sẵn dưới các tên đó trong thư viện. Chương trình dựng cấu trúc giao dịch bằng API cấp thấp hơn. Bước ký, kiểm tra cục bộ, phát giao dịch và xác nhận được ghi nhận riêng để phân biệt lỗi script với lỗi mạng.
- **Giới hạn của bằng chứng.** Script hợp lệ khi thử tại máy chưa chứng minh giao dịch chắc chắn được nhận trên mạng. Node còn kiểm tra UTXO tồn tại, chưa bị tiêu và các quy tắc khác; sau đó mới có thể chuyển tiếp và xác nhận trong block.

# Tài liệu tham khảo

1. Đề *Understanding Bitcoin’s Scripting Language*, Lab 02, Blockchain course, HCMUS (2026).
2. Andreas M. Antonopoulos và David A. Harding. *Mastering Bitcoin*, ấn bản 3. O’Reilly, 2023.
3. [Bitcoin Developer Guide: Transactions](https://developer.bitcoin.org/devguide/transactions.html).
4. [BIP 16: Pay to Script Hash](https://bips.dev/16/) và [BIP 94: Testnet4](https://bips.dev/94/).
5. [python-bitcoinlib](https://github.com/petertodd/python-bitcoinlib) và [mempool.space REST API](https://mempool.space/docs/api/rest).
