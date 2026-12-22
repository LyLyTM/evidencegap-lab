# evidencegap-lab

Mô phỏng chính xác quy mô nhỏ của khoảng cách đủ–cần
(sufficiency–necessity gap) trong tổng hợp task cho agent tìm kiếm đa
phương thức: bằng chứng dùng để dựng một câu hỏi trả lời được chưa chắc
là bằng chứng cần thiết để giải nó.

## Nguồn cảm hứng và phạm vi tái dựng

Bài báo: *More Evidence to Build Than to Answer: The
Sufficiency-Necessity Gap in Task Synthesis for Multimodal Search Agent
Post-Training* — Zi-Ao Ma, Liyan Liu, Zhijing Wu, Xiaohan Yu, Lang Mei,
Chong Chen, Li Huang, Chao Feng, Jinchao Ma, Sichen Kang, Siyu Mo, Eric
Tao, Xian-Ling Mao (arXiv:2612.34262, nộp 21/12/2026,
https://arxiv.org/abs/2612.34262v1). Chỉ đọc abstract, chưa đọc toàn
văn. Abstract công bố: bằng chứng đủ để dựng query chưa chắc cần để
giải — fact thị giác khôi phục được bằng text, tiền đề dự định bị
bypass, đáp án trung gian rò vào prompt; framework EvidenceWeave ghép
quan hệ nguyên tử thành phụ thuộc nhiều bước, giữ đáp án trung gian ẩn,
cho tỉ lệ khôi phục đáp án trực tiếp thấp hơn query công khai và phụ
thuộc mạnh vào truy cập thị giác trực tuyến; fine-tune Qwen3.5-27B cải
thiện trên năm benchmark lõi. Các khẳng định đó là của tác giả, chưa
được tái lập ở đây.

Tái dựng tường minh của lab này (thư viện chuẩn thuần, xác suất
`Fraction` chính xác bằng liệt kê toàn bộ cờ độc lập):

- **Đồ thị bằng chứng**: fact lá truy xuất được qua kênh `visual` /
  `text` / `both`; đáp án trung gian không truy xuất được, chỉ suy ra
  bằng rule (AND tiền đề → kết luận; nhiều rule cùng kết luận là OR).
  Chuỗi `a_i` cần `{a_{i-1}, v_i}`; họ song song (dư thừa) và họ AND
  nhiều nhánh; DAG phân lớp ngẫu nhiên có seed.
- **Ba kênh gap**: fact thị giác khôi phục bằng text (xác suất `r` mỗi
  fact), rule tắt premise-free suy ra đáp án trung gian (bypass, `b`),
  đáp án trung gian rò vào prompt (leak, `l`).
- **Đo lường**: giải được khi chỉ có text, khôi phục đáp án trực tiếp
  (không truy xuất gì), tập đủ tối thiểu (liệt kê tập con), backbone
  (giao mọi tập đủ tối thiểu), necessity vận hành (cấm một fact thì
  task thành không giải được), và phần bằng chứng thị giác mà solver
  rẻ nhất thực sự dùng (đường suy diễn chi phí tối thiểu AND–OR).
- **Can thiệp kiểu EvidenceWeave**: đóng cả ba kênh (bỏ khôi phục text,
  bỏ rule tắt, bỏ leak) và đo lại; lọc bằng solver (chỉ giữ task không
  giải được bằng text) và độ lệch phân phối độ dài chuỗi gây ra.

## Phát hiện chính (kiểm chứng bằng test + benchmark)

- **Kéo dài chuỗi gần như không đóng được gap khi có bypass/leak**: với
  `r=1/2, b=l=1/5`, xác suất giải được chỉ bằng text là 60,00% (L=1),
  47,20% (L=2), 41,79% (L=4), 41,24% (L=6) — bão hoà quanh 41% thay vì
  tiến về 0. Riêng kênh khôi phục text thì suy giảm mũ đúng `r^L`
  (L=4: 6,25%); sàn bão hoà đến từ điểm bắt đầu muộn (shortcut/leak ở
  bước cuối chỉ còn cần ít fact khôi phục được). Thêm bước suy luận
  không thay thế được việc đóng kênh bypass.
- **Khôi phục trực tiếp bằng đúng `b`, không phụ thuộc độ dài**: direct
  recovery cần shortcut ngay bước cuối, nên L=1..6 đều 20,00% khi
  `b=1/5`. Task dài hơn không an toàn hơn trước đáp án rò ở bước cuối.
- **Leak vô hình với bộ lọc solver**: riêng leak `l=1/5` (L=4) cho
  no-visual = 0% và direct = 0% — qua mọi kiểm tra lọc thông thường —
  nhưng necessity kỳ vọng chỉ còn 73,80%. Ngược lại riêng khôi phục
  text cho no-visual 6,25% mà necessity vẫn 100%: gap kênh truy cập và
  gap bằng chứng là hai thứ khác nhau, đo một thứ không suy ra thứ kia.
- **Trong chuỗi, solver rẻ nhất dùng đúng phần bằng chứng cần thiết**:
  tỉ lệ necessity kỳ vọng bằng đúng tỉ lệ bằng chứng thị giác được
  dùng ở mọi L (L=6: 34,49% cả hai) — vì điểm bắt đầu muộn nhất quyết
  định cả hai. Necessity sụp nhanh theo `b`: L=5, `b=0/0,1/0,2/0,4` cho
  100% / 73,71% / 53,79% / 27,67%.
- **Cấu trúc OR tự nó đã là gap**: census 400 DAG phân lớp ngẫu nhiên
  (chính xác từng task): bằng chứng dựng trung bình 3,00 fact nhưng tập
  đủ tối thiểu chỉ 1,03 và backbone 0,95; 63,25% giải được không cần
  thị giác, 37,75% khôi phục trực tiếp; necessity trung bình 31,58%,
  solver rẻ nhất dùng 35,29% bằng chứng thị giác dự định. Họ AND 3×3
  có backbone = toàn bộ 9 fact, họ song song 3×3 backbone rỗng với tập
  đủ tối thiểu 3 — cùng lượng bằng chứng dựng, necessity trái ngược.
- **Weave đóng kênh nhưng không xoá gap cấu trúc**: sau can thiệp,
  direct 37,75% → 0%, no-visual 63,25% → 12,75% (phần còn lại là fact
  text dự định thật), necessity 31,58% → 62,50% — vẫn xa 100% vì các
  lựa chọn OR trong DAG tự thân cho đường vòng hợp lệ. Đóng ba kênh
  rò là cần nhưng chưa đủ; muốn necessity cao phải kiểm soát cả tính
  dư thừa của đồ thị suy diễn.
- **Dư thừa đánh đổi độ bền lấy necessity**: chuỗi L=4, mỗi fact hỏng
  truy xuất với `e=1/10`: 1 đường cho độ bền 65,61% và no-visual
  6,25%; 3 đường song song nâng độ bền lên 95,93% nhưng no-visual lên
  17,60%; 6 đường: 99,83% so 32,11% (`1-(1-(1-e)^L)^paths` so
  `1-(1-r^L)^paths`). Task càng khó hỏng càng dễ giải tắt.
- **Lọc bằng solver làm lệch phân phối**: giữ chỉ task không giải được
  bằng text dịch hậu nghiệm độ dài chuỗi từ đều 16,67% thành 12,30%
  (L=1) tới 18,06% (L=6) — tập huấn luyện sau lọc dài hơn hệ thống so
  với tập dựng, và mức lệch bão hoà cùng sàn gap ở trên.

## Chạy

```bash
python3 -m unittest discover -s tests   # 21 test
PYTHONPATH=. python3 benchmarks/benchmark.py
```

## English summary

Exact small-scale simulation of the sufficiency–necessity gap in
multimodal search task synthesis (inspired by arXiv:2612.34262,
abstract only). Evidence leaves are retrievable through visual/text
channels; intermediate answers are only derivable via AND/OR rules.
Three gap channels — text-recoverability of visual facts, premise-free
shortcut rules, and leaked intermediate answers — are enumerated exactly
with `Fraction` probabilities. Findings: lengthening the reasoning
chain barely closes the gap once bypass/leak exist (text-only solvability
saturates near 41% instead of decaying like `r^L`); direct-answer
recovery equals the final-step shortcut rate at every length; leaks are
invisible to solver-based filtering yet cut expected necessity to
73.8%; in a chain the cheapest solver exercises exactly the necessary
evidence; random layered DAGs have construction evidence 3.00 vs
minimal sufficient 1.03 and backbone 0.95; EvidenceWeave-style fixes
zero direct recovery and raise necessity from 31.6% to 62.5% but cannot
remove OR-structure redundancy; parallel redundancy trades robustness
(65.6% → 99.8%) against text-only solvability (6.25% → 32.1%).

## Việc tiếp theo (v0.2)

Đọc toàn văn đối chiếu định nghĩa direct-answer recovery và cách
EvidenceWeave ghép quan hệ nguyên tử; solver có chi phí kênh không đều
(thị giác đắt hơn text) và tìm kiếm lặp có ngân sách; necessity theo
khả năng (visual acquisition vs interpretation) thay vì theo fact;
gap khi fact khôi phục được một phần (độ tin cậy hữu tỉ); tối ưu hoá
Pareto necessity–độ bền theo cấu trúc DAG thay vì chỉ số đường song
song.
