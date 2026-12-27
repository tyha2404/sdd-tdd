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

## Quy trình

```mermaid
flowchart TD
    feature(["Tính năng mới"]) --> specify["Spec<br/>bạn duyệt"] --> plan["Plan<br/>bạn duyệt"] --> tasks["Tasks<br/>bạn duyệt"]
    tasks --> e2eRed["E2E test<br/>ĐỎ"] --> red["Unit hoặc integration test<br/>ĐỎ"] --> green["Code tối thiểu<br/>XANH"] --> refactor["Refactor"]
    refactor -- "hành vi tiếp theo" --> red
    refactor -- "story đã đủ" --> e2eGreen["E2E test<br/>XANH"]
    e2eGreen -- "story tiếp theo" --> e2eRed
    e2eGreen --> converge["So code và test<br/>với spec"]
    converge -- "còn thiếu" --> e2eRed
    converge --> gate["scripts/tdd gate"] --> done(["Xong"])
    bug(["Lỗi"]) --> bugRed["Test tái hiện lỗi<br/>ĐỎ"] --> bugGreen["Sửa<br/>XANH"] -- "--no-feature" --> gate

    classDef human fill:#fde68a,stroke:#b45309,color:#111
    classDef bad fill:#fecaca,stroke:#b91c1c,color:#111
    classDef good fill:#bbf7d0,stroke:#15803d,color:#111
    class specify,plan,tasks human
    class e2eRed,red,bugRed bad
    class e2eGreen,green,bugGreen,done good
```

Vàng là chỗ bạn duyệt, đỏ là test phải thất bại, xanh là test phải đạt. Sơ đồ đầy đủ nằm trong
[hướng dẫn](src/sdd_tdd/assets/guide.vi.md).

## `init` làm gì

- Cài Spec Kit, preset test-first và workflow có ba cổng duyệt.
- Dò framework test và linter, ghi vào `.specify/tdd.json`. Tự nhận Vitest, Jest, Playwright, `node --test`, Go, cargo và pytest,
  kể cả repo có nhiều phần. Framework khác thì khai báo tay bằng runner `junit` hoặc `exit`.
- Thêm `scripts/tdd`, `docs/sdd-tdd.md` và một mục trong `CLAUDE.md` / `AGENTS.md`.
- Thêm `--hooks` nếu muốn Claude Code được nhắc khi sửa code mà không có test nào đang đỏ (`--no-hooks` để gỡ).

Muốn biết test có kiểm tra đủ không, `scripts/tdd mutate` cố ý làm hỏng từng chỗ nhỏ trên các dòng bạn vừa sửa và báo lại chỗ nào
không test nào nhận ra.

Sửa lỗi không cần spec, chỉ cần `scripts/tdd red BUG-12 <test>` rồi `green`. Trong CI, chạy `scripts/tdd gate --no-feature`.

Cập nhật: `uv tool upgrade sdd-tdd`, rồi chạy lại `sdd-tdd init` trong dự án. Constitution, `tdd.json` và file bạn đã sửa được giữ nguyên. File của Spec Kit có thay đổi chưa commit thì
lệnh dừng lại; `--force` để ghi đè.

Agent khác: `sdd-tdd init --integration codex` (danh sách: `sdd-tdd specify integration list`). Trên Windows hãy dùng WSL.

Muốn đóng góp, xem [CONTRIBUTING.md](CONTRIBUTING.md). Giấy phép: [Apache-2.0](LICENSE).
