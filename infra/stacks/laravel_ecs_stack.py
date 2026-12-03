from aws_cdk import (
    CfnOutput,
    Duration,
    RemovalPolicy,
    Stack,
    aws_ec2 as ec2,
    aws_ecr as ecr,
    aws_ecs as ecs,
    aws_elasticloadbalancingv2 as elbv2,
    aws_iam as iam,
    aws_logs as logs,
    aws_secretsmanager as secretsmanager,
)
from constructs import Construct

# これらの名前は .aws/task-definition.json と GitHub Actions のワークフローでも使っている。
# 変える場合は3か所をそろえること。
PROJECT = "laravel-ecs-demo"
CONTAINER_NAME = "app"
CONTAINER_PORT = 80


class LaravelEcsStack(Stack):
    """Laravel を ECS Fargate で動かすためのインフラ一式。

    アプリのタスク定義は Git (.aws/task-definition.json) で管理し、
    GitHub Actions が新しいリビジョンを登録する。このスタックはサービスを
    作るための「仮のタスク定義」(nginx) だけを持つ。
    """

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        github_repo: str,
        github_branch: str,
        create_oidc_provider: bool,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # --- Network -----------------------------------------------------
        # 費用を抑えるためパブリックサブネットのみ (NAT Gateway なし)。
        # タスクはパブリックIPを持ち、ECR からのイメージ取得に使う。
        vpc = ec2.Vpc(
            self,
            "Vpc",
            max_azs=2,
            nat_gateways=0,
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="public", subnet_type=ec2.SubnetType.PUBLIC, cidr_mask=24
                )
            ],
        )

        alb_sg = ec2.SecurityGroup(
            self, "AlbSecurityGroup", vpc=vpc, description="ALB: HTTP from the internet"
        )
        alb_sg.add_ingress_rule(ec2.Peer.any_ipv4(), ec2.Port.tcp(80), "HTTP")

        service_sg = ec2.SecurityGroup(
            self, "ServiceSecurityGroup", vpc=vpc, description="ECS tasks: HTTP from the ALB only"
        )
        service_sg.add_ingress_rule(alb_sg, ec2.Port.tcp(CONTAINER_PORT), "HTTP from ALB")

        # --- Container registry and logs ----------------------------------
        repository = ecr.Repository(
            self,
            "Repository",
            repository_name=PROJECT,
            removal_policy=RemovalPolicy.DESTROY,
            empty_on_delete=True,
            lifecycle_rules=[
                ecr.LifecycleRule(max_image_count=10, description="Keep the latest 10 images")
            ],
        )

        log_group = logs.LogGroup(
            self,
            "LogGroup",
            log_group_name=f"/ecs/{PROJECT}",
            retention=logs.RetentionDays.ONE_MONTH,
            removal_policy=RemovalPolicy.DESTROY,
        )

        # --- Laravel APP_KEY ----------------------------------------------
        # 32文字の英数字。Laravel は "base64:" なしの32バイト文字列もキーとして使える。
        app_key = secretsmanager.Secret(
            self,
            "AppKey",
            secret_name=f"{PROJECT}/app-key",
            description="Laravel APP_KEY",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                password_length=32, exclude_punctuation=True
            ),
            removal_policy=RemovalPolicy.DESTROY,
        )

        # --- IAM roles for the tasks ----------------------------------------
        execution_role = iam.Role(
            self,
            "ExecutionRole",
            role_name=f"{PROJECT}-execution-role",
            assumed_by=iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AmazonECSTaskExecutionRolePolicy"
                )
            ],
        )
        app_key.grant_read(execution_role)

        task_role = iam.Role(
            self,
            "TaskRole",
            role_name=f"{PROJECT}-task-role",
            assumed_by=iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
        )

        # --- Load balancer ---------------------------------------------------
        alb = elbv2.ApplicationLoadBalancer(
            self, "Alb", vpc=vpc, internet_facing=True, security_group=alb_sg
        )

        target_group = elbv2.ApplicationTargetGroup(
            self,
            "TargetGroup",
            vpc=vpc,
            port=CONTAINER_PORT,
            protocol=elbv2.ApplicationProtocol.HTTP,
            target_type=elbv2.TargetType.IP,
            # /up は Laravel 標準のヘルスチェック用ルート
            health_check=elbv2.HealthCheck(
                path="/up",
                healthy_http_codes="200",
                interval=Duration.seconds(15),
                healthy_threshold_count=2,
                unhealthy_threshold_count=3,
            ),
            deregistration_delay=Duration.seconds(15),
        )

        alb.add_listener(
            "HttpListener", port=80, open=False, default_target_groups=[target_group]
        )

        # --- ECS -------------------------------------------------------------
        cluster = ecs.Cluster(self, "Cluster", cluster_name=f"{PROJECT}-cluster", vpc=vpc)

        # サービスを作るための仮のタスク定義。/up に 200 を返す nginx。
        # 実際のアプリは GitHub Actions が同じファミリーの新しいリビジョンとして登録する。
        bootstrap_task_def = ecs.FargateTaskDefinition(
            self,
            "BootstrapTaskDefinition",
            family=PROJECT,
            cpu=256,
            memory_limit_mib=512,
            execution_role=execution_role,
            task_role=task_role,
        )
        bootstrap_task_def.add_container(
            CONTAINER_NAME,
            image=ecs.ContainerImage.from_registry("public.ecr.aws/nginx/nginx:stable-alpine"),
            port_mappings=[ecs.PortMapping(container_port=CONTAINER_PORT)],
            entry_point=["sh", "-c"],
            command=["echo ok > /usr/share/nginx/html/up && exec nginx -g 'daemon off;'"],
            logging=ecs.LogDrivers.aws_logs(stream_prefix="bootstrap", log_group=log_group),
        )

        service = ecs.FargateService(
            self,
            "Service",
            service_name=f"{PROJECT}-service",
            cluster=cluster,
            task_definition=bootstrap_task_def,
            desired_count=1,
            assign_public_ip=True,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
            security_groups=[service_sg],
            health_check_grace_period=Duration.seconds(60),
            min_healthy_percent=100,
            max_healthy_percent=200,
            # 新しいタスクが起動しない時は自動で前のリビジョンに戻す
            circuit_breaker=ecs.DeploymentCircuitBreaker(enable=True, rollback=True),
        )
        service.attach_to_application_target_group(target_group)

        # --- GitHub Actions (OIDC) -------------------------------------------
        github_oidc_url = "token.actions.githubusercontent.com"
        if create_oidc_provider:
            provider = iam.CfnOIDCProvider(
                self,
                "GithubOidcProvider",
                url=f"https://{github_oidc_url}",
                client_id_list=["sts.amazonaws.com"],
            )
            provider_arn = provider.attr_arn
        else:
            # アカウントに作成済みのプロバイダーを使う
            provider_arn = f"arn:aws:iam::{self.account}:oidc-provider/{github_oidc_url}"

        github_role = iam.Role(
            self,
            "GithubActionsRole",
            role_name=f"{PROJECT}-github-actions-role",
            max_session_duration=Duration.hours(1),
            assumed_by=iam.FederatedPrincipal(
                provider_arn,
                conditions={
                    "StringEquals": {
                        f"{github_oidc_url}:aud": "sts.amazonaws.com",
                        # 指定したリポジトリの指定ブランチからだけ使える
                        f"{github_oidc_url}:sub": f"repo:{github_repo}:ref:refs/heads/{github_branch}",
                    }
                },
                assume_role_action="sts:AssumeRoleWithWebIdentity",
            ),
        )

        # イメージの push
        repository.grant_pull_push(github_role)
        # タスク定義の登録とサービスの更新
        github_role.add_to_policy(
            iam.PolicyStatement(
                actions=["ecs:RegisterTaskDefinition", "ecs:DescribeTaskDefinition"],
                resources=["*"],
            )
        )
        github_role.add_to_policy(
            iam.PolicyStatement(
                actions=["ecs:UpdateService", "ecs:DescribeServices"],
                resources=[service.service_arn],
            )
        )
        github_role.add_to_policy(
            iam.PolicyStatement(
                actions=["iam:PassRole"],
                resources=[execution_role.role_arn, task_role.role_arn],
                conditions={"StringEquals": {"iam:PassedToService": "ecs-tasks.amazonaws.com"}},
            )
        )
        # インフラ用ワークフローの cdk deploy (cdk bootstrap が作ったロールを借りる)
        github_role.add_to_policy(
            iam.PolicyStatement(
                actions=["sts:AssumeRole"],
                resources=[f"arn:aws:iam::{self.account}:role/cdk-*"],
            )
        )

        # --- Outputs ---------------------------------------------------------
        CfnOutput(self, "AppUrl", value=f"http://{alb.load_balancer_dns_name}")
        CfnOutput(self, "GithubActionsRoleArn", value=github_role.role_arn)
        CfnOutput(self, "EcrRepositoryUri", value=repository.repository_uri)
        CfnOutput(self, "ClusterName", value=cluster.cluster_name)
        CfnOutput(self, "ServiceName", value=service.service_name)
