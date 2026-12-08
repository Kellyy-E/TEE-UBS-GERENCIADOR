FROM nginx:1.27-alpine
ENV GATEWAY_LISTEN_PORT=80 \
    MS_GESTAO_HOST=ms-gestao \
    MS_UBS_HOST=ms-ubs \
    MS_SAUDE_HOST=ms-saude \
    MS_AGENDA_HOST=ms-agenda \
    NGINX_ENVSUBST_FILTER="^(GATEWAY_LISTEN_PORT|MS_GESTAO_HOST|MS_UBS_HOST|MS_SAUDE_HOST|MS_AGENDA_HOST)$"
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
