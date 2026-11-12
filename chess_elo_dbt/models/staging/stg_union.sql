with olimpbase as (
    select
        cast(id2 as uinteger) as id,
        cast(period as date) as period,
        cast(name as varchar(255)) as name,
        cast(fed as char(3)) as fed,
        cast(null as utinyint) as sex,
        cast(elo as smallint) as elo,
        cast(games as smallint) as games,
        cast(null as utinyint) as k,
        cast(birthday as varchar(30)) as birthday,
        cast(case lower(trim(title))
            when 'g' then 1
            when 'm' then 2
            when 'f' then 3
            when 'h' then 5
            when 'wh' then 5
            else 0
        end as utinyint) as title,
        cast(case lower(trim(title))
            when 'wg' then 1
            when 'wm' then 2
            when 'wf' then 3
            else 0
        end as utinyint) as wtitle,
        cast(null as utinyint) as foa,
        cast(null as boolean) as otit_ia,
        cast(null as boolean) as otit_fa,
        cast(null as boolean) as otit_na,
        cast(null as boolean) as otit_io,
        cast(null as boolean) as otit_ao,
        cast(null as boolean) as otit_di,
        cast(null as boolean) as otit_ni,
        cast(null as boolean) as otit_fi,
        cast(null as boolean) as otit_ft,
        cast(null as boolean) as otit_fst,
        cast(null as boolean) as otit_li,
        cast(null as boolean) as otit_lsi,
        cast(null as boolean) as otit_sli,
        cast(null as boolean) as inactive
    from {{ ref('stg_olimpbase_new_ids') }}
    where period < '2001-01-01'
),

fide as (
    select
        id,
        period,
        name,
        fed,
        sex,
        elo,
        games,
        k,
        birthday,
        title,
        wtitle,
        foa,
        otit_ia,
        otit_fa,
        otit_na,
        otit_io,
        otit_ao,
        otit_di,
        otit_ni,
        otit_fi,
        otit_ft,
        otit_fst,
        otit_li,
        otit_lsi,
        otit_sli,
        inactive
    from {{ ref('stg_fide_union') }}
),

unioned as (
    select * from fide
    union all
    select * from olimpbase
),

with_birthday as (
    select
        *,
        cast(case
            when regexp_full_match(birthday, '\d{4}\.\d{2}\.\d{2}')
                then try_strptime(birthday, '%Y.%m.%d')
            when regexp_full_match(birthday, '\d{2}\.\d{2}\.\d{2}')
                then
                    try_strptime(
                        birthday[:6] || '19' || birthday[7:], '%d.%m.%Y'
                    )
            when regexp_full_match(birthday, '\d{2}\.\d{2}\.\d{4}')
                then try_strptime(birthday, '%d.%m.%Y')
            when birthday = '0000'
                then null
            when regexp_full_match(birthday, '\d{4}')
                then try_strptime(birthday || '.01.01', '%Y.%m.%d')
            when regexp_full_match(birthday, '\d{4}\.xx\.xx')
                then try_strptime(birthday[:4] || '.01.01', '%Y.%m.%d')
            when regexp_full_match(birthday, '\d{4}\.\d{2}\.xx')
                then try_strptime(birthday[:7] || '.01', '%Y.%m.%d')
            else null
        end as date) as birthday_date,
        cast(case
            when birthday is null then false
            when regexp_full_match(birthday, '\d{4}') then false
            when regexp_full_match(birthday, '\d{4}\.xx\.xx') then false
            when regexp_full_match(birthday, '\d{4}\.\d{2}\.xx') then false
            when regexp_full_match(birthday, '\d{4}\.\d{2}\.\d{2}')
                then try_strptime(birthday, '%Y.%m.%d') is not null
            when regexp_full_match(birthday, '\d{2}\.\d{2}\.\d{2}')
                then
                    try_strptime(
                        birthday[:6] || '19' || birthday[7:], '%d.%m.%Y'
                    ) is not null
            when regexp_full_match(birthday, '\d{2}\.\d{2}\.\d{4}')
                then try_strptime(birthday, '%d.%m.%Y') is not null
            else false
        end as boolean) as is_birthday_exact
    from unioned
)

select
    id,
    period,
    name,
    fed,
    sex,
    elo,
    games,
    k,
    birthday_date as birthday,
    is_birthday_exact,
    title,
    wtitle,
    foa,
    otit_ia,
    otit_fa,
    otit_na,
    otit_io,
    otit_ao,
    otit_di,
    otit_ni,
    otit_fi,
    otit_ft,
    otit_fst,
    otit_li,
    otit_lsi,
    otit_sli,
    inactive
from with_birthday
