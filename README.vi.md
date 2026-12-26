[English](README.md)

# sdd-tdd

Cài quy trình SDD (viết đặc tả trước, bằng [Spec Kit](https://github.com/github/spec-kit)) và TDD (test đỏ rồi mới xanh, có nhật
ký) vào bất kỳ dự án nào bằng một lệnh.

## Dùng

Cần [uv](https://docs.astral.sh/uv/) và macOS hoặc Linux. Spec Kit đi kèm sẵn, không phải cài riêng.

```sh
uv tool install git+https://github.com/tyha2404/sdd-tdd
cd du-an-cua-ban
sdd-tdd init --lang vi       # bỏ --lang vi để có hướng dẫn tiếng Anh
```

Sau đó xem lại `.specify/tdd.json`, commit, mở Claude Code và gõ `/speckit-specify <tính năng>`. Hướng dẫn đầy đủ nằm ở
`docs/sdd-tdd.md` trong dự án vừa cài.

Đồng đội và CI không cần cài package: mọi thứ đã nằm trong repo của dự án, và `scripts/tdd` chỉ cần Python 3.9+.

## `init` làm gì

- Cài Spec Kit, preset test-first và workflow có ba cổng duyệt.
- Dò framework test và linter, ghi vào `.specify/tdd.json`. Tự nhận Vitest, Jest, Playwright, `node --test`, Go, cargo và pytest,
  kể cả repo có nhiều phần. Framework khác thì khai báo tay bằng runner `junit` hoặc `exit`.
- Thêm `scripts/tdd`, `docs/sdd-tdd.md` và một mục trong `CLAUDE.md` / `AGENTS.md`.
- Thêm `--hooks` nếu muốn Claude Code được nhắc khi sửa code mà không có test nào đang đỏ (`--no-hooks` để gỡ).

Sửa lỗi không cần spec, chỉ cần `scripts/tdd red BUG-12 <test>` rồi `green`. Trong CI, chạy `scripts/tdd gate --no-feature`.

Cập nhật: `uv tool upgrade sdd-tdd`, rồi chạy lại `sdd-tdd init` trong dự án. Constitution, `tdd.json` và file bạn đã sửa được giữ nguyên. File của Spec Kit có thay đổi chưa commit thì
lệnh dừng lại; `--force` để ghi đè.

Agent khác: `sdd-tdd init --integration codex` (danh sách: `sdd-tdd specify integration list`). Trên Windows hãy dùng WSL.

Muốn đóng góp, xem [CONTRIBUTING.md](CONTRIBUTING.md). Giấy phép: [Apache-2.0](LICENSE).
