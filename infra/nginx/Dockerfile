FROM nginx:1.28-alpine
COPY front/PROJEKT_FRONT_ani_final/*.html /usr/share/nginx/html/
COPY front/PROJEKT_FRONT_ani_final/*.pdf /usr/share/nginx/html/
COPY front/PROJEKT_FRONT_ani_final/css/ /usr/share/nginx/html/css/
COPY front/PROJEKT_FRONT_ani_final/js/ /usr/share/nginx/html/js/
COPY front/PROJEKT_FRONT_ani_final/image/ /usr/share/nginx/html/image/
COPY infra/nginx/default.conf.template /etc/nginx/templates/default.conf.template
