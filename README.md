# Text_Extraction_PDF

横書きPDFから文字を抽出し、UTF-8のテキストとして出力するPython製CLIです。ページごとに一段組と二段組を判定します。処理はローカルで完結します。

## Windowsで使う

Python 3.14で動作確認しています。PowerShellでこのフォルダーに移動し、初回に次のコマンドを実行します。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

付属のPDFを読み取り、結果を画面に表示します。

```powershell
.\.venv\Scripts\python.exe extract.py "test\二段組.pdf"
```

ファイルに保存するには `-o` で新しいファイル名を指定します。既存ファイルは上書きしません。

```powershell
.\.venv\Scripts\python.exe extract.py "test\二段組.pdf" -o "結果.txt"
```

## 読み順を調整する

| オプション | 動作 |
| --- | --- |
| `--columns auto`（既定） | 中央付近の単語の少ない位置を探し、両側の文字量から段組を判定 |
| `--columns 1` | ページ全幅を上から行ごとに抽出 |
| `--columns 2` | 中央で二分し、左段の全文に続けて右段を抽出 |

段とページの間には空行を入れます。全幅の表や見出しが混在すると読み順が崩れる場合があります。二段固定ではその見出しも左右に分割されます。縦書き、左右の幅が異なる段組、表では読み順が崩れる場合があります。

OCRには対応していません。画像だけのページは空欄になり、全ページで文字が取得できない場合はエラーになります。パスワード入力が必要なPDFは対象外です。

終了コードは成功時に0、読み書きの失敗時に1、引数の誤りで2です。

## テスト

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s test -v
```

## 論文の数式・画像・参考文献

`--assets` に新規フォルダーを指定すると、抽出した素材を保存します。本文も必要な場合は `-o` を併用してください。

```powershell
.\.venv\Scripts\python.exe extract.py paper.pdf --assets result -o paper.txt
```

| 保存先 | 内容 |
| --- | --- |
| equations/ | 中央付近に独立して配置された数式のPNG。隣接した複数行の式はまとめて保存 |
| images/ | 埋め込み画像の表示領域を216 dpiで描画したPNG |
| figures/ | Figure 1: などの図番号の上側を切り出したPNG。線や文字で構成された図も対象 |
| references.txt | References、Bibliography、参考文献の見出し以降にある [1] や 1. 形式の文献を1件1行で保存 |
| manifest.json | 各項目のページ番号、画像の相対パスと座標、数式の抽出文字、図説明の先頭行、文献一覧 |

座標は左上を基準にポイント単位で記録します。画像のある種類だけフォルダーが作られます。図と埋め込み画像には重複があります。数式の文字列は検索用で、分数や添字の配置はPNGで確認してください。LaTeX変換、本文中の数式には対応していません。レイアウトによっては見出しの混入や抽出漏れがあります。二段組の文献一覧は `--columns 2` で左右に分けて処理できます。数式と図は段ごとに検出し、図説明が段をまたぐ場合は全幅を使います。番号のない文献はぶら下げインデントから区切りを推定し、出力順に番号を付けます。

### arXivでの検証

Vaswani et al., [Attention Is All You Need](https://arxiv.org/abs/1706.03762) の15ページ版で確認しました。図1〜5、埋め込み画像3点、数式5ブロック（式1〜3と番号なし2組）、文献1〜40を抽出しました。図3には節見出しも含まれます。

以下の手順で検証用PDFを用意すると、通常のテスト実行時に論文の統合テストも実行します。PDFと抽出物はGitの管理対象外です。

```powershell
New-Item -ItemType Directory -Force verification
foreach ($id in '1512.03385','1706.03762','1810.04805') {
    Invoke-WebRequest "https://arxiv.org/pdf/$id" -OutFile "verification/$id.pdf"
    Start-Sleep -Seconds 3
}
.\.venv\Scripts\python.exe -m unittest discover -s test -v
```

二段組でも次の2件を確認しました。文献数は抽出した項目数です。本文のハイフネーションや数式の記号、各文献の文字列全体の完全性は保証しません。

| 検証用PDF | 図 | 独立数式の抽出ブロック | 文献 |
| --- | --- | --- | --- |
| [ResNet](https://arxiv.org/abs/1512.03385) | 7 | 2 | 50（番号付き） |
| [BERT](https://arxiv.org/abs/1810.04805) | 5 | 0 | 56（字下げから推定） |

## GitHub Actions

push、プルリクエスト、手動実行でRuffの静的解析・整形確認、セキュリティ規則（S）、pip-auditによる直接・間接依存の監査、unittestを実行します。通常のCIでは外部PDFが必要な3件はスキップします。Actionsの「Python checks」を手動実行すると、arXivから3件を取得し、test/papers.sha256と一致する場合に統合テストも実行します。論文の改版時は差分を確認してからハッシュと期待値を更新してください。

## LaTeXの原式を保存する

論文PDFに対応するarXiv IDを指定すると、arXivからTeXソースを取得して独立数式を保存します。外部に送るのはIDで、PDFはアップロードしません。版を固定するには末尾に `v1` などを付けます。

```powershell
.\.venv\Scripts\python.exe extract.py paper.pdf --assets result --arxiv 1706.03762
```

手元にソースがあれば、ネットワーク接続なしでも実行できます。

```powershell
.\.venv\Scripts\python.exe extract.py paper.pdf --assets local-result --tex-source source.tar.gz
```

- UTF-8の単一 .tex または .tar.gz を指定します。分割原稿ではアーカイブ内の `\input{...}` と `\include{...}` をたどります。入力と展開後のサイズ上限は各32 MiBです。
- `equations.tex` に独立数式を、`manifest.json` の `latex` に各原式と出典ファイル名を保存します。Transformerで5ブロック、ResNetで2ブロックを確認しました。
- PDF単体の数式OCRやインライン数式には対応していません。PDFとソースの版や内容の一致は検証しません。PNGと原式は別々に記録します。
- 出力は原稿の断片です。独自マクロやパッケージ定義が必要な場合があります。コメントや条件分岐などのTeX構文を完全には解釈しません。取得したTeXは自動コンパイルしません。
