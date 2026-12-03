# laravel-ecs-demo

GitHub Actions、CDK（Python）、ECS Fargate を使って Laravel アプリを AWS にデプロイする構成のサンプルです。

```mermaid
flowchart LR
    dev[開発者] -- git push --> gh[GitHub]
    gh -- "Deploy app<br/>(app/ の変更)" --> ecr[(ECR)]
    gh -- "タスク定義を登録<br/>サービスを更新" --> ecs
    gh -- "Deploy infra<br/>(infra/ の変更)" --> cfn[CloudFormation]
    cfn -. 作成 .-> ecs
    user[ブラウザ] -- HTTP:80 --> alb[ALB] --> ecs[ECS Fargate<br/>Laravel コンテナ]
    ecs -- イメージ取得 --> ecr
    ecs -- APP_KEY --> sm[(Secrets Manager)]
    ecs -- ログ --> cw[(CloudWatch Logs)]
```

## 役割分担

| 何を | どこで管理 | 誰が反映 |
| --- | --- | --- |
| VPC、ALB、ECS クラスター、サービス、ECR、IAM ロール、APP_KEY | `infra/`（CDK） | 初回は手元から、2回目以降は「Deploy infra」ワークフロー |
| タスク定義（CPU、メモリ、環境変数など） | `.aws/task-definition.json` | 「Deploy app」ワークフロー |
| Laravel アプリと Docker イメージ | `app/` | 「Deploy app」ワークフロー |

GitHub Actions は アクセスキーを使わず、OIDC で AWS の IAM ロールを借ります。そのロールも CDK が作ります。

## フォルダ構成

```
laravel-ecs-demo/
├── .github/workflows/
│   ├── deploy-app.yml        # アプリのビルドとデプロイ
│   └── deploy-infra.yml      # cdk deploy
├── .aws/task-definition.json # ECS タスク定義（Git 管理）
├── app/                      # Laravel 13
│   ├── Dockerfile            # Amazon Linux 2023 + Apache + PHP 8.4 (PHP-FPM)
│   └── docker/               # Apache / PHP / PHP-FPM の設定と起動スクリプト
└── infra/                    # CDK (Python)
    ├── app.py
    ├── cdk.json              # ← GitHub リポジトリ名をここに書く
    └── stacks/laravel_ecs_stack.py
```

## 必要なもの

- AWS アカウント（管理者権限のユーザーで AWS CLI v2 が使えること）
- GitHub アカウント
- 手元の PC に Git、Python 3.9 以上、Node.js 22 以上

Docker は手元に無くても大丈夫です（イメージは GitHub Actions 上で作ります）。

## 手順

### 1. `infra/cdk.json` を書き換える

```json
"context": {
  "githubRepo": "<GitHubユーザー名>/laravel-ecs-demo",
  "githubBranch": "main",
  "createOidcProvider": true
}
```

`createOidcProvider` は、AWS アカウントに GitHub 用の OIDC プロバイダーがすでにあるかで決めます。

```bash
aws iam list-open-id-connect-providers
```

結果に `token.actions.githubusercontent.com` が含まれていれば `false`、無ければ `true` にします（1つのアカウントに同じものは1つしか作れません）。

### 2. GitHub にリポジトリを作って push する

GitHub で空のリポジトリ（例: `laravel-ecs-demo`）を作り、このフォルダを `main` ブランチに push します。

```bash
cd laravel-ecs-demo
git init -b main
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/<GitHubユーザー名>/laravel-ecs-demo.git
git push -u origin main
```

> push すると「Deploy app」と「Deploy infra」が自動で動いて失敗しますが、まだ AWS 側の準備が無いためなので問題ありません。

### 3. 手元からインフラを作る（初回のみ）

```bash
cd infra
python3 -m venv .venv
source .venv/bin/activate            # Windows は .venv\Scripts\activate
pip install -r requirements.txt
npm install -g aws-cdk

export AWS_REGION=ap-northeast-1     # 東京リージョン
cdk bootstrap                        # CDK の準備（実行済みのアカウントでもう一度実行しても問題なし）
cdk deploy
```

5〜10分ほどで終わり、最後に次のような出力が表示されます。

```
Outputs:
LaravelEcsDemoStack.AppUrl = http://Larave-Alb-xxxx.ap-northeast-1.elb.amazonaws.com
LaravelEcsDemoStack.GithubActionsRoleArn = arn:aws:iam::123456789012:role/laravel-ecs-demo-github-actions-role
...
```

この時点で `AppUrl` を開くと、仮のコンテナ（nginx）が動いているので空白ページや 404 が出ます。これで正常です。

### 4. GitHub にロールを登録する

GitHub のリポジトリで **Settings → Secrets and variables → Actions** を開きます。

- **Secrets** タブ → New repository secret
  - Name: `AWS_ROLE_ARN`
  - Value: 手順3で出た `GithubActionsRoleArn`
- 東京以外のリージョンを使う場合だけ、**Variables** タブで `AWS_REGION` を追加

### 5. アプリをデプロイする

GitHub の **Actions → Deploy app → Run workflow** を押します（以降は `app/` を変更して push するだけで動きます）。

5〜10分で完了します。完了後に `AppUrl` を開くと、Laravel のページに PHP のバージョンやデプロイしたコミットが表示されます。

## いつもの使い方

- **アプリを直す**: `app/` を変更して `main` に push → 「Deploy app」が動く
- **CPU、メモリ、環境変数を変える**: `.aws/task-definition.json` を変更して push → 「Deploy app」が動く
- **インフラを変える**: `infra/` を変更して push → 「Deploy infra」が動く

## 注意点

- **CDK でサービスを変更した時**: `infra/` でサービスや仮のタスク定義（`BootstrapTaskDefinition`）を変更すると、CloudFormation がサービスを仮の nginx に戻します。その場合は「Deploy app」を手動で実行し直してください。ALB やセキュリティグループなど、サービス以外の変更なら影響はありません。
- **composer.lock**: Laravel の雛形には含まれていません。依存パッケージのバージョンを固定するために、手元で `cd app && composer install` を実行し、できた `composer.lock` をコミットすることをおすすめします。
- **このサンプルが本番向けでない点**:
  - HTTP のみ（HTTPS にするには ACM 証明書と 443 のリスナーを追加）
  - NAT Gateway を使わず、パブリックサブネットにタスクを置いている（費用削減のため）
  - データベースなし（セッションは Cookie、キャッシュはファイル）

## 費用の目安（東京リージョン、常時起動）

ALB、Fargate（0.5 vCPU / 1 GB × 1タスク）、パブリック IPv4 アドレスを合わせて**月 50〜60 ドル程度**です。試し終わったら次の手順で削除してください。

## 後片付け

```bash
cd infra
source .venv/bin/activate
cdk destroy
```

`cdk destroy` だけでは残るものと、その対処です。

- **APP_KEY のシークレット**: 削除予約（30日）の状態で残ります。その間にもう一度 `cdk deploy` すると「同じ名前のシークレットが削除予約中」のエラーになるので、先に完全削除します。

  ```bash
  aws secretsmanager delete-secret --secret-id laravel-ecs-demo/app-key --force-delete-without-recovery
  ```

- **GitHub Actions が登録したタスク定義のリビジョン**: 費用はかかりません。気になる場合は ECS コンソールの「タスク定義」から登録解除できます。

## うまくいかない時

| 症状 | 確認するところ |
| --- | --- |
| Configure AWS credentials で `Not authorized to perform sts:AssumeRoleWithWebIdentity` | `cdk.json` の `githubRepo` と `githubBranch` が実際のリポジトリ名とブランチ名に一致しているか、Secret `AWS_ROLE_ARN` が正しいか |
| Deploy to Amazon ECS が終わらない、失敗する | ECS コンソール → クラスター → サービス →「デプロイとイベント」タブのイベント |
| タスクがすぐ止まる | CloudWatch Logs のロググループ `/ecs/laravel-ecs-demo`（Laravel と Apache のログが出ます） |
| ページが 503 になる | ターゲットグループのヘルスチェック（`/up` が 200 を返しているか） |
