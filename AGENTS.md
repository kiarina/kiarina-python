# AGENTS.md

このリポジトリで作業するエージェント向けのガイドラインです。

## 作業前に読むもの

あらゆるタスクを開始する前に、下記を必ず把握してください。
- `pyproject.toml`
- `README.md`
- `mise.toml`
- `.mise/tasks/`
- `Makefile`
- 下の「タスク一覧」と、着手するタスクの `tasks/` ファイル
- 直近の 5 つの commit の commit message

また、`docs/` 以下のファイルも、最低限ファイルパスのリストを把握しておいてください。
そして、タスクに関連しそうなファイルの内容は、適宜把握してください。

コードの設計・追加・編集を行う場合、先に下記を把握してください。
- https://github.com/kiarina/crystal-architecture

### タスク管理の使い分け

- `tasks/` — 未完了タスク。1 タスク 1 ファイルで、背景・やること・進捗・申し送りを
  そのファイルに直接記載する
- `docs/` — 設計知識、再利用する手順
- `CHANGELOG.md` — PyPI にリリースする変更の記録
- 完了した作業そのものの経緯は git 履歴を正典とし、専用のログファイルは作りません

運用ルール:

- タスクに着手したら、進捗・未検証の懸念・踏んだ落とし穴・次の一手を該当の
  `tasks/` ファイルへ直接追記する
- 新しいタスク（今すぐ着手しない将来候補も含む）は `tasks/` にファイルを作り、
  下の「タスク一覧」へ 1 行追記する
- **タスクが完了したら、再利用する知見を該当する `docs/` へ、リリースが必要な変更を
  `CHANGELOG.md` へ移した上で、タスクファイルを削除し、「タスク一覧」から行を消す。**
  削除したファイルの全文は git 履歴で辿れるため、転記は要点だけで良い
- ファイル名は kebab-case とし、内容は `docs/` と同じく英語で記述する

## 実装前にユーザーの確認を得る

ユーザーから実装を依頼された場合は、すぐにファイルを編集せず、まず読み取り調査を行います。
調査後、追加・変更・削除するファイルを列挙し、各ファイルの変更内容、責務、公開 API や
他リポジトリへの影響、テスト・ドキュメントの更新予定を示した実装案をユーザーへ提示し、
明示的な承認を得てから実装を開始してください。

承認前に許可されるのは読み取り調査までです。ファイル編集、コード生成、format、依存関係の更新、
commit、push は行いません。ユーザーが確認の省略を明示した場合、または同じ変更対象・責務・
影響範囲の実装案を今回の作業ですでに承認している場合は、追加確認なしで進めて構いません。

pydantic-settings に関連したタスクを行う場合は、先に下記を把握してください。
- https://github.com/kiarina/pydantic-settings-manager

RunContext を受け取る component、registry、tool を追加・変更する場合は、先に下記を把握してください。
- docs/concepts/run-context-and-registries.md

chat provider（`kiarina-agi-text` の `chat_provider_impl`）や chat proxy（`chat_proxy`）を追加・変更する場合、または各社の LLM SDK の振る舞いを調べる場合は、先に下記を把握してください。
- docs/concepts/chat-providers.md

依存パッケージを追加・変更する場合、または `{mod}_impl.{name}` 以下を追加・変更する場合は、先に下記を把握してください。
- docs/concepts/implementation-optional-dependencies.md

新しいパッケージを追加する際は、作業前に下記を把握してください。
- docs/runbooks/add-new-package.md

パッケージを削除する際（PyPI からの削除を含む）は、作業前に下記を把握してください。
- docs/runbooks/remove-package.md

Makefile を追加・変更する場合、または依存更新の workflow（Dependency Update）の失敗や PR を扱う場合は、作業前に下記を把握してください。
- docs/playbooks/development-flow.md

コストがかかる pytest、またはモデルなどの重いファイルの download を伴う pytest を書く場合は、作業前に下記を把握してください。
- docs/playbooks/pytest-markers.md

外部サービス（ローカルサーバーや外部 API）に依存する pytest を書く場合は、作業前に下記を把握してください。
- docs/playbooks/external-service-tests.md

リリースする際は、作業前に下記を把握してください。
- docs/runbooks/release.md

## テキストの方針

すべてのテキストは、シンプルで、明確で、簡潔にしてください。

- ドキュメントは、この方針に沿って簡潔に書いてください。
- コメントは、コードから読み取れない事情がある場合にのみ書いてください。
- `__init__.py` の `__all__` と遅延 import のマッピングでは、import 元ごとにグループコメントを残してください。
- コードをグループ化する区切りコメント（`# ---...` とグループ名）は残してください。
- docstring は、原則として下記にのみ書いてください。
  - 公開する設定クラスやスキーマクラスの説明
  - 公開するグローバル変数や型の説明
- 名前から役割を推測できる場合は、docstring を書かないでください。
- フィールドには docstring を書かないでください。Pydantic の公開クラスでは、フィールドに `title` と `description` を設定してください。
- 各パッケージの README は、下記の資料にしたがって書いてください
  - docs/playbooks/package-readme-structure.md
  - パッケージの README は、他と異なり、公開 API のシグネチャを全て記載するなど、README のみでパッケージの使い方が理解できるようにする必要があります

## ドキュメントの運用

- ルートと各パッケージの README は `README.md` だけを作成し、英語で記述してください。
- `README.ja.md` など、言語別の README は作成しません。
- `docs/` と `tasks/` 以下のドキュメントも英語だけで記述してください。
- ユーザーとの相談や内容の検討は日本語で行って構いませんが、リポジトリへ残すドキュメントは英語を正典とします。
- `docs/` と `tasks/` のファイル名は kebab-case で統一してください。

## 変更後の確認

コードを変更した場合は、`make`（format・lint・型チェック）を実行して、通るか確認してください。

```bash
make
```

format は `make`（`mise run format`）に任せ、パッケージのディレクトリへ直接 `ruff format` をかけないでください。
ruff は README など Markdown の中の Python のコードまで整形します（2026-10-08、意図しない差分が出た）。
依存を足したり extra を変えたりした後は `make update`（`uv sync --all-packages --all-extras --all-groups`）で同期してください。
`--all-groups` を付けないと開発用の依存（`puremagic` など）が外れ、lint の mypy が落ちます。

また、修正したパッケージのテストが通るか確認してください。

```bash
mise run test <package_name>
```

全体のテストは下記で実行できます。

```bash
make test
```

## コミットするとき

**次の作業は別の担当者に引き継がれる**前提で作業してください。コミットの際、次に着手する人へ
追加で伝えるべきことがあれば該当する `tasks/` ファイルに記載してください（未検証の懸念・
踏んだ落とし穴・次の一手など）。今すぐ着手しない作業候補は新しい `tasks/` ファイル、
仕組みとして残す価値のある知見は該当する `docs/` へ振り分け、各 `tasks/` ファイルは
未完了の作業に保ちます。

## commit message と Pull Request タイトルの書き方

- commit message も、英語で `type(scope): subject` の Conventional Commits 形式で記述してください。
- Pull Request タイトルは、英語で `type(scope): subject` の Conventional Commits 形式で記述してください。
- 変更が特定のパッケージに限定される場合は、scope にそのパッケージ名を含めてください。
- 変更が複数のパッケージにまたがる場合は、scope に複数のパッケージ名をカンマ区切りで含めてください。
- 変更内容がプロジェクト全体に影響する場合は、scope は省略可能です。

## CHANGELOG の運用

PyPI にリリースする必要がある変更を commit する場合は、commit 直前にルート・`packages/kiarina/`・変更した各パッケージの `CHANGELOG.md` の `Unreleased` セクションへ変更内容を追記し（リリース対象は各パッケージの `Unreleased` で選ばれるため、漏れるとリリースされません）、対象の変更と同じ commit に含めてください。commit するまでは `CHANGELOG.md` を更新しないでください。

次の変更だけの場合は、`CHANGELOG.md` を更新しないでください。
- ドキュメント
- テスト
- CI/CD

PyPI にリリースする必要がある変更と、ドキュメント、テスト、CI/CD の変更が同じ commit に含まれる場合は、PyPI にリリースする必要がある変更だけを `Unreleased` に記録してください。

## テスト用のアセットの管理

テスト用のアセット（テキストファイルやバイナリファイルなど）は、下記で管理します。
- https://github.com/kiarina/test-assets

下記のコマンドを実行すると、`./tests/assets/` にダウンロードされます。
```sh
mise run test-assets:download
```

`./tests/assets/` は、各パッケージのテストで共有します。

## タスク一覧

各タスクの内容は `tasks/` のファイルだけに書き、ここはポインタ（1 ファイル 1 行）に保ちます。
ファイルの追加・削除のたびに、この一覧を更新してください。

### 次に着手・進行中

（なし）

### 相談待ち（合意してから着手する）

- [Make structured output reliable on models without forced tool choice](tasks/structured-output-via-json-output.md)
- [Make kiarina-agi-text work on Windows](tasks/kiarina-agi-text-on-windows.md)
- [Carry file contents inline in FileInfo for agents whose files live on remote nodes](tasks/file-info-inline-transfer.md)

### 待機中（着手すると決めたら「次に着手・進行中」へ移す）

- [Verify anthropic_vertex against Vertex AI](tasks/verify-anthropic-vertex-on-vertex-ai.md) — waiting for Claude quota on Vertex AI
