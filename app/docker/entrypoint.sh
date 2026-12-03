#!/bin/bash
set -euo pipefail

cd /var/www/html

# Build the config/route/view caches at startup, after ECS has injected
# the environment variables (APP_KEY etc.). Doing this at image build time
# would freeze empty values into the cache.
php artisan optimize

chown -R apache:apache storage bootstrap/cache

# PHP-FPM runs in the background, Apache stays in the foreground
mkdir -p /run/php-fpm
php-fpm --daemonize

exec /usr/sbin/httpd -D FOREGROUND
