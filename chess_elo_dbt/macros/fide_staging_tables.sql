{% macro fide_staging_tables() %}
    {% set tables = [] %}

    {% for year in range(1, 9) %}
        {% for month in ['jan', 'apr', 'jul', 'oct'] %}
            {% do tables.append('staging_%02d_%s' | format(year, month)) %}
        {% endfor %}
    {% endfor %}

    {% for month in ['jan', 'apr', 'jul', 'sep', 'nov'] %}
        {% do tables.append('staging_09_' ~ month) %}
    {% endfor %}

    {% for year in [10, 11] %}
        {% for month in ['jan', 'mar', 'may', 'jul', 'sep', 'nov'] %}
            {% do tables.append('staging_%02d_%s' | format(year, month)) %}
        {% endfor %}
    {% endfor %}

    {% for month in ['jan', 'mar', 'may', 'jul', 'aug'] %}
        {% do tables.append('staging_12_' ~ month) %}
    {% endfor %}

    {% for year in range(13, 16) %}
        {% for month in ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'] %}
            {% do tables.append('staging_%02d_%s' | format(year, month)) %}
        {% endfor %}
    {% endfor %}

    {% for month in ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug'] %}
        {% do tables.append('staging_16_' ~ month) %}
    {% endfor %}

    {% for month in ['sep', 'oct', 'nov', 'dec'] %}
        {% do tables.append('staging_16_' ~ month) %}
    {% endfor %}

    {% for year in range(17, 26) %}
        {% for month in ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'] %}
            {% do tables.append('staging_%02d_%s' | format(year, month)) %}
        {% endfor %}
    {% endfor %}

    {% for month in ['jan', 'feb', 'mar', 'apr'] %}
        {% do tables.append('staging_26_' ~ month) %}
    {% endfor %}

    {{ return(tables) }}
{% endmacro %}
