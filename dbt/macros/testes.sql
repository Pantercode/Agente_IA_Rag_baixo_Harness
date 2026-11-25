{% test nao_negativo(model, column_name) %}
select * from {{ model }} where {{ column_name }} < 0
{% endtest %}

{% test entre(model, column_name, minimo, maximo) %}
select * from {{ model }} where {{ column_name }} < {{ minimo }} or {{ column_name }} > {{ maximo }}
{% endtest %}
