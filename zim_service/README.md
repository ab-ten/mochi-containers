# zim_service

## 概要

Kiwix Serve による ZIM アーカイブのブラウザー閲覧と、OpenZIM MCP Server による MCP 接続を提供する rootless Podman サービスです。両コンテナは同じ ZIM ファイルを読み取り専用で共有します。

ZIM ファイルはデプロイ時に取得します。定期ダウンロードや旧版の自動削除は行いません。

## 前提と依存関係

- サービスユーザーは `zim_service`、ホームは `/home/zim_service` です。
- rootless Podman、Quadlet、systemd user manager を使用します。共通の前提は [デプロイ仕様](../docs/DEPLOYMENT.md) を参照してください。
- ホスト側のダウンロード処理には Bash、`curl`、`sha256sum`、`mktemp` が必要です。イメージ取得先と ZIM 配布元へのネットワーク接続、およびアーカイブを保存する空き容量を確保してください。
- HTTPS 公開には `nginx_rp` と `ssl_update` を使用します。全体デプロイは `ssl_update` → `zim_service` → `nginx_rp` の順序を前提とします。
- ZIM の保存先は既定でローカルディスクです。`NFS_GROUP_CHECK=No` によりサービス固有の NFS 所有権チェックを無効化しています。

## 主要パラメータ一覧

サービス固有値は `zim_service/Makefile`、共通値はルートの `Makefile` に定義されています。変更する場合は対応する `Makefile.local` を使用してください。

| パラメータ | 既定値・用途 |
| --- | --- |
| `SERVICE_NAME` / `SERVICE_USER` | `zim_service` |
| `SERVICE_PATH` | `${INSTALL_ROOT}/zim_service`（既定: `/srv/project/zim_service`） |
| `ZIM_FILES_DIR` | `${INSTALL_ROOT}/zim_files`。両コンテナで共有する保存先です。 |
| `KIWIX_PORT` | `9011`。`127.0.0.1:9011` からコンテナの `8080` へ転送します。 |
| `OPENZIM_PORT` | `9012`。`127.0.0.1:9012` からコンテナの `8000` へ転送します。 |
| `ZIM_DOWNLOAD_URLS` | 取得する HTTPS の `.zim` URL 一覧です。既定は下記の 2 ファイルです。 |
| `CERT_DOMAIN` | 共通必須変数です。公開ホスト名と証明書パスに使用します。 |
| `MAP_LOCAL_ADDRESS` | 共通必須変数です。nginx upstream の接続先に使用します。 |
| `SECRETS_DIR` | 共通のシークレット配置元です。 |

既定の取得対象は次のとおりです。

- `https://download.kiwix.org/zim/wikipedia/wikipedia_ja_all_nopic_2026-06.zim`
- `https://download.kiwix.org/zim/wikipedia/wikipedia_en_all_nopic_2026-06.zim`

共通必須変数の一覧は [デプロイ仕様](../docs/DEPLOYMENT.md#環境変数) を参照してください。`ZIM_FILES_DIR`、`KIWIX_PORT`、`OPENZIM_PORT` は `REPLACE_ADD_VAR` により設定ファイルへ置換されます。

## ディレクトリ・ボリューム構成

| 配置 | 用途 |
| --- | --- |
| `container.kiwix/Containerfile` | `ghcr.io/kiwix/kiwix-serve:3.8.2` を基に `localhost/zim_service-kiwix:dev` をビルドします。 |
| `container.openzim/Containerfile` | `ghcr.io/cameronrye/openzim-mcp:3.4.0` を基に `localhost/zim_service-openzim:dev` をビルドします。 |
| `container.random/` | ランダム記事 MCP サーバーの資材です。イメージのビルド時に Python の依存パッケージをインストールし、実行時にこのディレクトリを `/app` へ `:ro,Z` で bind mount します。 |
| `scripts/download-zim.sh` | ホスト上で ZIM ファイルを取得し、SHA-256 を検証します。 |
| `https_zim_service.conf` | Kiwix と MCP の nginx vhost 設定です。 |
| `home/.config/containers/systemd/` | 各コンテナの Quadlet 定義です。 |
| `${ZIM_FILES_DIR}` | 両コンテナの `/data` に `:ro,z` で bind mount します。 |

`pre-build-root` が保存先をサービスユーザーと `SERVICE_GROUP` の所有、権限 `0755` で作成し、`post-build-user` がサービスユーザー権限でダウンロードします。保存先は既定で `SERVICE_PATH` の外にあり、サービス資材の同期とは分離されています。

ダウンロード時は `${URL}.sha256` を取得し、一時ファイルへの転送とチェックサム検証が完了してから `.zim` として配置します。同名の空でないファイルが存在する場合は、再取得と再検証を省略します。

## 環境変数・シークレット

OpenZIM MCP 用に `${SECRETS_DIR}/zim_service.env-user` を用意してください。共通処理が `${SERVICE_PATH}/zim_service.env-user` へサービスユーザー所有、権限 `0600` で配置し、`openzim.container` の `EnvironmentFile=` で読み込みます。

Quadlet には次の環境変数が設定されています。

```ini
OPENZIM_MCP_TRANSPORT=http
OPENZIM_MCP_HOST=0.0.0.0
OPENZIM_MCP_TOOL_MODE=advanced
```

追加の環境変数・認証設定は、使用する OpenZIM MCP イメージの仕様に合わせて `zim_service.env-user` に記述してください。本リポジトリでは、追加項目の必須指定やサンプルは定義していません。追加設定がない場合も配置元ファイルは必要です。

## systemd / quadlet / timer 構成

Quadlet は `/home/zim_service/.config/containers/systemd/` に配置されます。

| 定義 | 生成される unit | 主な設定 |
| --- | --- | --- |
| `kiwix.container` | `kiwix.service` | `/data` の `*.zim` を対象に起動します。`NoNewPrivileges=true` を指定しています。 |
| `openzim.container` | `openzim.service` | HTTP transport、advanced tool mode で起動します。`Restart=on-failure` と `WantedBy=default.target` を指定しています。 |
| `random.container` | `random.service` | `kiwix.service` の後に、マウントした `/app/server.py` を Python で起動します。 |

専用の root unit、timer、path unit はありません。共通デプロイ処理が linger を有効化し、各コンテナを起動します。

unit のカスタマイズは `dropins/systemd/user/containers/zim_service/<unit>.d/user-*.conf` に配置してください。詳細は [drop-in 収集仕様](../docs/collect-systemd-dropins.md) を参照してください。

## 運用コマンド

リポジトリルートで実行します。

```bash
sudo make deploy
sudo make zim_service-deploy
sudo make stop
sudo make zim_service-stop
```

`make deploy` / `make stop` は全サービス、`make zim_service-deploy` / `make zim_service-stop` は本サービスのみを対象とします。`_local/` を使用する場合の入口は [ローカルカスタマイズ手順](../docs/local-customization.md) を参照してください。

ログは次のコマンドで確認します。

```bash
sudo journalctl -M "zim_service@.host" --user -u kiwix.service -u openzim.service
```

## 連携メモ

- Kiwix は `https://kiwix.${CERT_DOMAIN}/` と `https://zim_service.${CERT_DOMAIN}/` で公開します。
- TLS 証明書は nginx コンテナ内の `/run/nginx-certs/_.${CERT_DOMAIN}.crt` と対応する `.key` を参照します。
- `https_zim_service.conf` は `nginx_rp` の `pre-build-root` で収集されます。本サービス単体のデプロイ後、公開設定の変更を反映するには `sudo make nginx_rp-deploy` も実行してください。

### MCP エンドポイント

MCP クライアントには、`${CERT_DOMAIN}` を実際のドメイン名に置き換えた HTTPS URL を指定してください。両ホストとも `/mcp` に完全一致するリクエストを転送し、それ以外のパスには 404 を返します。

| サーバー | 接続先 | 用途 |
| --- | --- | --- |
| OpenZIM MCP | `https://openzim-mcp.${CERT_DOMAIN}/mcp` | ZIM アーカイブ内の記事を検索・取得します。 |
| ランダム記事 MCP | `https://kiwix-random-mcp.${CERT_DOMAIN}/mcp` | `list_contents` で設定済みアーカイブと抽選の重みを確認し、`random_article` でランダムな記事のパスと表示名を取得します。 |

- OpenZIM MCP の nginx 設定は、`Authorization` ヘッダーを上流へ渡し、`Mcp-Session-Id` レスポンスヘッダーをクライアントへ転送します。認証の検証処理は nginx 設定内にはありません。応答バッファリングを無効化し、読み取りタイムアウトを 300 秒に設定しています。
- ランダム記事 MCP はステートレスな Streamable HTTP で提供します。有効化は信頼済みネットワーク内を前提とします。

## トラブルシュート / 注意点

- 配布元がファイルや `.sha256` を提供していない場合、またはチェックサムが一致しない場合はデプロイが失敗します。取得 URL と配布状況を確認してください。
- URL を新版へ変更しても旧ファイルは削除されません。Kiwix は `*.zim` を対象とするため、不要な旧版は運用上の判断で整理してください。
- 既存ファイルの破損は再デプロイだけでは検出・修復されません。必要な場合はチェックサムを確認し、対象ファイルを退避して再取得してください。
- SELinux の共有ラベル指定は `:ro,z` です。同じ保存先を 2 コンテナで共有するため、専用ラベルの `:Z` へ変更しないでください。アクセス拒否時は保存先の所有権、読み取り・探索権限、SELinux context を確認してください。
- ホスト側ポートはループバック限定です。nginx upstream は `${MAP_LOCAL_ADDRESS}` を参照するため、nginx コンテナから公開ポートへ到達できることを確認してください。
- systemd user unit の状態確認には `sudo systemctl -M "zim_service@.host" --user status kiwix.service openzim.service` を使用してください。
