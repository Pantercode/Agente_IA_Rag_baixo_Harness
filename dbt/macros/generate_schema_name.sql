{# Usa o nome exato do schema configurado (sem prefixo do target), para que o
   agente leia sempre "analytics" e nunca "analytics_staging". #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}{{ target.schema }}{%- else -%}{{ custom_schema_name | trim }}{%- endif -%}
{%- endmacro %}
