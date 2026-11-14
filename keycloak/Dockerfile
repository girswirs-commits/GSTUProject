FROM quay.io/keycloak/keycloak:26.8.1 AS builder
COPY --chown=keycloak:keycloak keycloak/keycloak.conf /opt/keycloak/conf/keycloak.conf
RUN /opt/keycloak/bin/kc.sh build
COPY --chown=keycloak:keycloak keycloak/gstu-realm.jsonc /tmp/gstu-realm.jsonc
COPY --chown=keycloak:keycloak keycloak/render-realm.sh /tmp/render-realm.sh
RUN mkdir -p /opt/keycloak/data/import && /bin/bash /tmp/render-realm.sh /tmp/gstu-realm.jsonc /opt/keycloak/data/import/gstu-realm.json

FROM quay.io/keycloak/keycloak:26.8.1
COPY --from=builder --chown=keycloak:keycloak /opt/keycloak/ /opt/keycloak/
COPY --chown=keycloak:keycloak --chmod=755 keycloak/entrypoint.sh /opt/keycloak/bin/gstu-entrypoint.sh
USER keycloak
EXPOSE 8080 9000
ENTRYPOINT ["/opt/keycloak/bin/gstu-entrypoint.sh"]
CMD ["start", "--optimized", "--import-realm"]
