<!DOCTYPE html>
<html lang="ja">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{{ config('app.name') }} on ECS Fargate</title>
    <style>
        :root { color-scheme: light dark; --bg: #f6f7f9; --card: #ffffff; --text: #1d2330; --muted: #5c6577; --accent: #f05340; --line: #e3e6ec; }
        @media (prefers-color-scheme: dark) { :root { --bg: #12151b; --card: #1b2029; --text: #e8ebf1; --muted: #9aa3b5; --line: #2a303b; } }
        * { box-sizing: border-box; }
        body { margin: 0; min-height: 100vh; display: grid; place-items: center; background: var(--bg); color: var(--text); font-family: system-ui, -apple-system, "Hiragino Sans", "Noto Sans JP", sans-serif; padding: 24px 16px; }
        main { width: 100%; max-width: 560px; background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 32px 28px; }
        .badge { display: inline-block; font-size: 12px; font-weight: 600; color: var(--accent); border: 1px solid var(--accent); border-radius: 999px; padding: 2px 10px; }
        h1 { font-size: 24px; margin: 14px 0 6px; }
        p.lead { margin: 0 0 24px; color: var(--muted); line-height: 1.6; }
        dl { display: grid; grid-template-columns: max-content 1fr; gap: 10px 18px; margin: 0; font-size: 14px; }
        dt { color: var(--muted); }
        dd { margin: 0; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; word-break: break-all; }
    </style>
</head>
<body>
    <main>
        <span class="badge">Deployed by GitHub Actions</span>
        <h1>Hello from ECS Fargate 👋</h1>
        <p class="lead">このページは Laravel の Blade で描画され、ALB 経由で ECS Fargate のコンテナから返されています。</p>
        <dl>
            <dt>Laravel</dt><dd>{{ app()->version() }}</dd>
            <dt>PHP</dt><dd>{{ PHP_VERSION }}</dd>
            <dt>環境</dt><dd>{{ app()->environment() }}</dd>
            <dt>コンテナ</dt><dd>{{ gethostname() }}</dd>
            <dt>リビジョン</dt><dd>{{ config('app.revision') }}</dd>
            <dt>表示時刻</dt><dd>{{ now()->timezone('Asia/Tokyo')->format('Y-m-d H:i:s') }} JST</dd>
        </dl>
    </main>
</body>
</html>
