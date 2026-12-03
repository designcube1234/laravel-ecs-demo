#!/usr/bin/env python3
import os

import aws_cdk as cdk

from stacks.laravel_ecs_stack import LaravelEcsStack

app = cdk.App()

# 設定は cdk.json の "context" に書く
github_repo = app.node.try_get_context("githubRepo") or ""
if not github_repo or github_repo.startswith("YOUR_"):
    raise ValueError(
        'cdk.json の "githubRepo" を「GitHubのユーザー名/リポジトリ名」に書き換えてください'
    )

LaravelEcsStack(
    app,
    "LaravelEcsDemoStack",
    github_repo=github_repo,
    github_branch=app.node.try_get_context("githubBranch") or "main",
    # cdk.json では true/false、コマンドラインの -c では文字列で渡ってくる
    create_oidc_provider=str(app.node.try_get_context("createOidcProvider")).lower() == "true",
    env=cdk.Environment(
        account=os.getenv("CDK_DEFAULT_ACCOUNT"),
        region=os.getenv("CDK_DEFAULT_REGION", "ap-northeast-1"),
    ),
)

app.synth()
