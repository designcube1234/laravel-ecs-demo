# Laravel on Amazon Linux 2023 (Apache + PHP-FPM)
FROM public.ecr.aws/amazonlinux/amazonlinux:2023

ARG PHP_VERSION=8.4

# Install Apache, PHP and the tools Composer needs
RUN dnf install -y --allowerasing \
        httpd \
        unzip \
        git \
        curl \
        php${PHP_VERSION} \
        php${PHP_VERSION}-cli \
        php${PHP_VERSION}-common \
        php${PHP_VERSION}-fpm \
        php${PHP_VERSION}-mbstring \
        php${PHP_VERSION}-mysqlnd \
        php${PHP_VERSION}-opcache \
        php${PHP_VERSION}-xml \
        php${PHP_VERSION}-gd \
        php${PHP_VERSION}-bcmath \
        php${PHP_VERSION}-intl \
        php${PHP_VERSION}-process \
    && dnf clean all \
    && rm -rf /var/cache/dnf \
    && php --version

# Composer (copied from the official image)
COPY --from=composer:2 /usr/bin/composer /usr/local/bin/composer

# Apache: serve Laravel's public/ directory and log to the container output
RUN rm -f /etc/httpd/conf.d/welcome.conf \
    && sed -i 's|^ErrorLog .*|ErrorLog /dev/stderr|' /etc/httpd/conf/httpd.conf \
    && sed -i 's|^\(\s*\)CustomLog .*|\1CustomLog /dev/stdout combined|' /etc/httpd/conf/httpd.conf
COPY docker/apache/laravel.conf /etc/httpd/conf.d/laravel.conf

# PHP / PHP-FPM settings
COPY docker/php/99-app.ini /etc/php.d/99-app.ini
COPY docker/php-fpm/zz-docker.conf /etc/php-fpm.d/zz-docker.conf

WORKDIR /var/www/html
ENV COMPOSER_ALLOW_SUPERUSER=1

# Install PHP dependencies first so this layer is cached between builds
COPY composer.json composer.lock* ./
RUN composer install --no-dev --no-interaction --no-scripts --no-autoloader --prefer-dist

# Copy the application and finish the Composer install
COPY . .
RUN composer dump-autoload --optimize --no-dev \
    && mkdir -p storage/logs storage/framework/cache/data storage/framework/sessions \
                storage/framework/views bootstrap/cache \
    && chown -R apache:apache storage bootstrap/cache

COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

EXPOSE 80

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
