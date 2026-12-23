-- ============================================================================
-- 核心查询清单（与系统“查询”页同源：页面直接读取并执行本文件）
-- 每条查询以 -- @id 开头；@tags 为知识点，@desc 为业务含义
-- 全部语句在 MySQL 8 与内置 SQLite 演示库上均可运行
-- ============================================================================
USE diplomacy_db;

-- @id q01
-- @title 逾期与红灯行动的完整来源链路
-- @tags 七表内连接,筛选,排序
-- @desc 从落实行动一路追溯到成果文件、议题、会议、机制，回答“哪场会议的承诺没有兑现”。
SELECT m.code AS 机制, c.title AS 会议, ag.title AS 议题, od.title AS 成果文件,
       ai.title AS 落实行动, org.name AS 牵头机构, ai.due_date AS 截止日期, ai.progress_pct AS 进度
FROM action_items ai
JOIN organizations org ON org.id = ai.lead_org_id
JOIN outcome_docs od   ON od.id = ai.outcome_doc_id
JOIN agendas ag        ON ag.id = od.agenda_id
JOIN conferences c     ON c.id = ag.conference_id
JOIN mechanisms m      ON m.id = c.mechanism_id
JOIN v_action_risk_overview v ON v.action_id = ai.id
WHERE v.risk_level = 'red'
ORDER BY ai.due_date;

-- @id q02
-- @title 各机制会议数、成果数与平均履约率
-- @tags 内连接,分组聚合,HAVING
-- @desc 只列出办会两场及以上的机制，按平均履约率从高到低排列。
SELECT m.code AS 机制, m.name AS 名称,
       COUNT(*) AS 会议数, SUM(s.doc_count) AS 成果数, SUM(s.action_count) AS 行动数,
       ROUND(SUM(s.progress_sum) * 1.0 / NULLIF(SUM(s.action_count), 0), 1) AS 平均履约率
FROM mechanisms m
JOIN v_conference_summary s ON s.mechanism_id = m.id
GROUP BY m.id, m.code, m.name
HAVING COUNT(*) >= 2
ORDER BY 平均履约率 DESC;

-- @id q03
-- @title 参会最活跃的国家排名
-- @tags 分组聚合,窗口函数 RANK
-- @desc 按参会次数排名，次数相同名次并列。
SELECT *
FROM (
    SELECT RANK() OVER (ORDER BY COUNT(*) DESC) AS 名次,
           co.name_zh AS 国家, co.region AS 区域,
           COUNT(*) AS 参会次数, COUNT(DISTINCT c.mechanism_id) AS 涉及机制数
    FROM conference_participants cp
    JOIN countries co  ON co.id = cp.country_id
    JOIN conferences c ON c.id = cp.conference_id
    GROUP BY co.id, co.name_zh, co.region
) t
WHERE 名次 <= 10
ORDER BY 名次, 国家;

-- @id q04
-- @title 治理领域与年份交叉统计
-- @tags 条件聚合,行转列
-- @desc 观察各治理领域议题数量的年度变化，反映全球治理关注点迁移。
SELECT ag.domain AS 治理领域,
       SUM(CASE WHEN YEAR(c.start_date) = 2022 THEN 1 ELSE 0 END) AS y2022,
       SUM(CASE WHEN YEAR(c.start_date) = 2023 THEN 1 ELSE 0 END) AS y2023,
       SUM(CASE WHEN YEAR(c.start_date) = 2024 THEN 1 ELSE 0 END) AS y2024,
       SUM(CASE WHEN YEAR(c.start_date) = 2025 THEN 1 ELSE 0 END) AS y2025,
       SUM(CASE WHEN YEAR(c.start_date) = 2026 THEN 1 ELSE 0 END) AS y2026,
       COUNT(*) AS 合计
FROM agendas ag
JOIN conferences c ON c.id = ag.conference_id
GROUP BY ag.domain
ORDER BY 合计 DESC;

-- @id q05
-- @title 有议题但没有成果文件的会议
-- @tags 相关子查询,NOT EXISTS
-- @desc 找出尚未形成成果的会议，例如未达成总括性文件的 COP31、仍在会期内的第81届联大。
SELECT c.code AS 会议编号, c.title AS 会议, c.status AS 状态, c.start_date AS 开始日期,
       (SELECT COUNT(*) FROM agendas g WHERE g.conference_id = c.id) AS 议题数
FROM conferences c
WHERE EXISTS (SELECT 1 FROM agendas g WHERE g.conference_id = c.id)
  AND NOT EXISTS (
        SELECT 1 FROM outcome_docs od JOIN agendas g ON g.id = od.agenda_id
        WHERE g.conference_id = c.id)
ORDER BY c.start_date;

-- @id q06
-- @title 参加了二十国集团全部已闭幕会议的国家
-- @tags 关系代数除法,双重 NOT EXISTS
-- @desc 不存在任何一场该国没有参加的 G20 会议，即“全勤”国家。
SELECT co.name_zh AS 国家, co.region AS 区域
FROM countries co
WHERE NOT EXISTS (
    SELECT 1 FROM conferences c
    JOIN mechanisms m ON m.id = c.mechanism_id
    WHERE m.code = 'G20' AND c.status = 'concluded'
      AND NOT EXISTS (
            SELECT 1 FROM conference_participants cp
            WHERE cp.conference_id = c.id AND cp.country_id = co.id))
ORDER BY co.id;

-- @id q07
-- @title 履约率高于本机制平均水平的会议
-- @tags 公用表表达式 WITH,自比较
-- @desc 在同一机制内部横向比较，找出落实较好的会议。
WITH conf AS (
    SELECT mechanism_id, conference_id, avg_progress_pct FROM v_conference_summary WHERE action_count > 0
), mech AS (
    SELECT mechanism_id, ROUND(AVG(avg_progress_pct), 1) AS mech_avg FROM conf GROUP BY mechanism_id
)
SELECT m.code AS 机制, c.title AS 会议, conf.avg_progress_pct AS 会议履约率, mech.mech_avg AS 机制均值
FROM conf
JOIN mech          ON mech.mechanism_id = conf.mechanism_id
JOIN conferences c ON c.id = conf.conference_id
JOIN mechanisms m  ON m.id = conf.mechanism_id
WHERE conf.avg_progress_pct > mech.mech_avg
ORDER BY m.code, conf.avg_progress_pct DESC;

-- @id q08
-- @title 中国方案落地情况
-- @tags 多对多连接,视图,思政主题
-- @desc 统计各项中国理念与全球倡议对应的成果文件、会议、行动数量与平均履约率。
SELECT name AS 中国方案, proposed_date AS 提出日期, doc_count AS 关联成果, explicit_count AS 其中文件写入,
       conference_count AS 涉及会议, action_count AS 落实行动, avg_progress_pct AS 平均履约率
FROM v_initiative_progress
ORDER BY doc_count DESC;

-- @id q09
-- @title 中国主场外交与参与对比
-- @tags UNION ALL,分组聚合,思政主题
-- @desc 对比中国主办与参与他国主办会议的数量、成果与履约情况。
SELECT '中国主办' AS 类型, COUNT(*) AS 会议数, SUM(s.doc_count) AS 成果数, SUM(s.action_count) AS 行动数,
       ROUND(SUM(s.progress_sum) * 1.0 / NULLIF(SUM(s.action_count), 0), 1) AS 平均履约率
FROM v_conference_summary s
JOIN countries co ON co.id = s.host_country_id
WHERE co.iso_code = 'CHN'
UNION ALL
SELECT '中国参与他国主办', COUNT(*), SUM(s.doc_count), SUM(s.action_count),
       ROUND(SUM(s.progress_sum) * 1.0 / NULLIF(SUM(s.action_count), 0), 1)
FROM v_conference_summary s
JOIN countries co               ON co.iso_code = 'CHN'
JOIN conference_participants cp ON cp.conference_id = s.conference_id AND cp.country_id = co.id
WHERE s.host_country_id <> co.id;

-- @id q10
-- @title 年度成果数量与累计值
-- @tags 窗口函数 SUM OVER,分组聚合
-- @desc 逐年累计成果文件数量，展示多边合作成果的积累过程。
SELECT 年份, 当年成果, SUM(当年成果) OVER (ORDER BY 年份) AS 累计成果
FROM (
    SELECT YEAR(adopted_date) AS 年份, COUNT(*) AS 当年成果
    FROM outcome_docs GROUP BY YEAR(adopted_date)
) t
ORDER BY 年份;

-- @id q11
-- @title 牵头机构工作量与风险
-- @tags 内连接,条件聚合,LIMIT
-- @desc 牵头两项及以上行动的机构，按红灯数、行动数排序，供督办使用。
SELECT lead_agency AS 牵头机构, COUNT(*) AS 行动数,
       SUM(CASE WHEN risk_level = 'red' THEN 1 ELSE 0 END)    AS 红灯,
       SUM(CASE WHEN risk_level = 'yellow' THEN 1 ELSE 0 END) AS 黄灯,
       ROUND(AVG(progress_pct), 1) AS 平均进度
FROM v_action_risk_overview
GROUP BY lead_agency
HAVING COUNT(*) >= 2
ORDER BY 红灯 DESC, 行动数 DESC
LIMIT 10;

-- @id q12
-- @title 同时参加金砖与上合会议的国家
-- @tags 集合交运算,IN 子查询
-- @desc 两个机制的共同参与国，体现全球南方合作网络的交叉。
SELECT co.name_zh AS 国家, co.region AS 区域
FROM countries co
WHERE co.id IN (SELECT cp.country_id FROM conference_participants cp
                JOIN conferences c ON c.id = cp.conference_id
                JOIN mechanisms m  ON m.id = c.mechanism_id WHERE m.code = 'BRICS')
  AND co.id IN (SELECT cp.country_id FROM conference_participants cp
                JOIN conferences c ON c.id = cp.conference_id
                JOIN mechanisms m  ON m.id = c.mechanism_id WHERE m.code = 'SCO')
ORDER BY co.id;
