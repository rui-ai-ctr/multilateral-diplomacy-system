-- ============================================================================
-- 多边外交视角下国际会议与外交活动管理系统 (V2.0)
-- MySQL 8.0 完整建表 DDL + 索引 + 双触发器 + 3业务视图 + 存储过程
-- ============================================================================

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

CREATE DATABASE IF NOT EXISTS diplomacy_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE diplomacy_db;

-- ----------------------------------------------------------------------------
-- 1. 用户与 RBAC 角色表
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS audit_logs;
DROP TABLE IF EXISTS action_items;
DROP TABLE IF EXISTS outcome_docs;
DROP TABLE IF EXISTS agendas;
DROP TABLE IF EXISTS conference_participants;
DROP TABLE IF EXISTS conferences;
DROP TABLE IF EXISTS countries;
DROP TABLE IF EXISTS mechanisms;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    username        VARCHAR(64) NOT NULL UNIQUE COMMENT '登录用户名',
    full_name       VARCHAR(100) NOT NULL COMMENT '真实姓名/职务',
    email           VARCHAR(120) NOT NULL UNIQUE COMMENT '邮箱',
    hashed_password VARCHAR(255) NOT NULL COMMENT 'bcrypt 密码哈希',
    role            ENUM('admin', 'diplomat', 'analyst') NOT NULL DEFAULT 'analyst' COMMENT 'RBAC 角色',
    department      VARCHAR(120) DEFAULT '多边外交司' COMMENT '所属机构/司局',
    is_active       TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否启用',
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统用户与角色表';

-- ----------------------------------------------------------------------------
-- 2. 多边外交机制表 (要素一)
-- ----------------------------------------------------------------------------
CREATE TABLE mechanisms (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    code            VARCHAR(32) NOT NULL UNIQUE COMMENT '机制简称代码，如 G20/BRICS/APEC',
    name            VARCHAR(120) NOT NULL COMMENT '机制中文名称',
    full_name       VARCHAR(255) NOT NULL COMMENT '机制英文全称',
    category        VARCHAR(64) NOT NULL COMMENT '分类：全球治理/区域合作/气候专题/南南合作',
    founded_year    INT DEFAULT NULL COMMENT '成立年份',
    headquarters    VARCHAR(120) DEFAULT '轮值主席国' COMMENT '常设秘书处/总部',
    description     TEXT COMMENT '机制定位与职能简介',
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_mechanisms_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='多边外交机制表';

-- ----------------------------------------------------------------------------
-- 3. 国家基础库 (全球治理地理映射)
-- ----------------------------------------------------------------------------
CREATE TABLE countries (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    iso_code        CHAR(3) NOT NULL UNIQUE COMMENT 'ISO 3166-1 Alpha-3 代码',
    name_zh         VARCHAR(80) NOT NULL COMMENT '国家中文名',
    name_en         VARCHAR(100) NOT NULL COMMENT '国家英文名',
    map_name        VARCHAR(100) NOT NULL COMMENT 'ECharts GeoJSON 匹配名称',
    region          VARCHAR(64) NOT NULL COMMENT '大洲/区域',
    longitude       DECIMAL(9, 4) NOT NULL COMMENT '经度',
    latitude        DECIMAL(9, 4) NOT NULL COMMENT '纬度',
    is_g20          TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否G20成员',
    is_brics        TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否金砖成员',
    is_un_p5        TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否安理会常任理事国',
    INDEX idx_countries_region (region),
    INDEX idx_countries_map_name (map_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='全球国家地理与成员属性库';

-- ----------------------------------------------------------------------------
-- 4. 国际会议与外交活动表 (要素二)
-- ----------------------------------------------------------------------------
CREATE TABLE conferences (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    mechanism_id    INT NOT NULL COMMENT '所属多边机制ID',
    code            VARCHAR(64) NOT NULL UNIQUE COMMENT '会议唯一编号',
    title           VARCHAR(200) NOT NULL COMMENT '会议中文全称',
    theme           VARCHAR(255) DEFAULT '' COMMENT '会议核心主题',
    host_country_id INT NOT NULL COMMENT '东道国ID',
    host_city       VARCHAR(100) NOT NULL COMMENT '举办城市',
    start_date      DATE NOT NULL COMMENT '开始日期',
    end_date        DATE NOT NULL COMMENT '结束日期',
    year            INT NOT NULL COMMENT '举办年份',
    status          ENUM('planned', 'ongoing', 'concluded') NOT NULL DEFAULT 'concluded' COMMENT '会议状态',
    level           ENUM('summit', 'ministerial', 'senior_official', 'working_group') NOT NULL DEFAULT 'summit' COMMENT '会议级别',
    summary         TEXT COMMENT '会议背景与战略意义摘要',
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_conf_mechanism FOREIGN KEY (mechanism_id) REFERENCES mechanisms(id) ON DELETE RESTRICT,
    CONSTRAINT fk_conf_host_country FOREIGN KEY (host_country_id) REFERENCES countries(id) ON DELETE RESTRICT,
    INDEX idx_conf_year (year),
    INDEX idx_conf_mechanism_year (mechanism_id, year),
    INDEX idx_conf_host_country (host_country_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='国际会议与多边峰会台账';

-- ----------------------------------------------------------------------------
-- 5. 会议参会国关联表 (多对多)
-- ----------------------------------------------------------------------------
CREATE TABLE conference_participants (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    conference_id    INT NOT NULL,
    country_id       INT NOT NULL,
    role_type        ENUM('host', 'member', 'guest', 'observer') NOT NULL DEFAULT 'member' COMMENT '参会身份',
    delegation_level VARCHAR(64) DEFAULT '国家元首/政府首脑' COMMENT '代表团级别',
    UNIQUE KEY uk_conf_country (conference_id, country_id),
    CONSTRAINT fk_cp_conf FOREIGN KEY (conference_id) REFERENCES conferences(id) ON DELETE CASCADE,
    CONSTRAINT fk_cp_country FOREIGN KEY (country_id) REFERENCES countries(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='会议参会国家关联表';

-- ----------------------------------------------------------------------------
-- 6. 核心议题表 (要素三)
-- ----------------------------------------------------------------------------
CREATE TABLE agendas (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    conference_id   INT NOT NULL COMMENT '所属会议ID',
    code            VARCHAR(64) NOT NULL COMMENT '议题编号',
    title           VARCHAR(200) NOT NULL COMMENT '议题名称',
    domain          VARCHAR(64) NOT NULL COMMENT '治理领域：气候能源/数字AI/贸易金融/粮食安全/和平安全/发展合作',
    priority        ENUM('high', 'medium', 'low') NOT NULL DEFAULT 'high' COMMENT '优先级',
    description     TEXT COMMENT '议题讨论要点与分歧/共识',
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_agenda_conf FOREIGN KEY (conference_id) REFERENCES conferences(id) ON DELETE CASCADE,
    INDEX idx_agenda_conf (conference_id),
    INDEX idx_agenda_domain (domain)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='会议核心议题表';

-- ----------------------------------------------------------------------------
-- 7. 成果文件表 (要素四)
-- ----------------------------------------------------------------------------
CREATE TABLE outcome_docs (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    conference_id   INT NOT NULL COMMENT '所属会议ID',
    agenda_id       INT DEFAULT NULL COMMENT '关联核心议题ID',
    doc_no          VARCHAR(64) NOT NULL COMMENT '成果文号',
    title           VARCHAR(240) NOT NULL COMMENT '成果文件标题',
    doc_type        ENUM('declaration', 'communique', 'action_plan', 'treaty', 'initiative') NOT NULL DEFAULT 'declaration' COMMENT '文件类型',
    adopted_date    DATE NOT NULL COMMENT '通过日期',
    binding_level   ENUM('legally_binding', 'politically_binding', 'voluntary') NOT NULL DEFAULT 'politically_binding' COMMENT '约束力等级',
    summary         TEXT COMMENT '核心承诺与关键条款摘要',
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_doc_conf FOREIGN KEY (conference_id) REFERENCES conferences(id) ON DELETE CASCADE,
    CONSTRAINT fk_doc_agenda FOREIGN KEY (agenda_id) REFERENCES agendas(id) ON DELETE SET NULL,
    INDEX idx_doc_conf (conference_id),
    INDEX idx_doc_agenda (agenda_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='外交会议成果文件表';

-- ----------------------------------------------------------------------------
-- 8. 落实行动项表 (要素五)
-- ----------------------------------------------------------------------------
CREATE TABLE action_items (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    conference_id    INT NOT NULL COMMENT '所属会议ID',
    outcome_doc_id   INT NOT NULL COMMENT '来源成果文件ID',
    code             VARCHAR(64) NOT NULL COMMENT '行动编号',
    title            VARCHAR(240) NOT NULL COMMENT '落实行动内容',
    lead_agency      VARCHAR(120) NOT NULL COMMENT '牵头落实机构/部门',
    target_country_id INT DEFAULT NULL COMMENT '重点协作国/东道国ID',
    due_date         DATE NOT NULL COMMENT '计划完成截止日',
    progress_pct     INT NOT NULL DEFAULT 0 COMMENT '落实进度百分比 (0-100)',
    status           ENUM('not_started', 'in_progress', 'completed', 'delayed') NOT NULL DEFAULT 'in_progress' COMMENT '执行状态',
    risk_level       ENUM('green', 'yellow', 'red') NOT NULL DEFAULT 'green' COMMENT '红黄绿灯风险等级',
    last_updated_by  VARCHAR(64) NOT NULL DEFAULT 'system' COMMENT '最后操作人',
    updated_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_action_conf FOREIGN KEY (conference_id) REFERENCES conferences(id) ON DELETE CASCADE,
    CONSTRAINT fk_action_doc FOREIGN KEY (outcome_doc_id) REFERENCES outcome_docs(id) ON DELETE CASCADE,
    CONSTRAINT fk_action_country FOREIGN KEY (target_country_id) REFERENCES countries(id) ON DELETE SET NULL,
    CONSTRAINT chk_progress_range CHECK (progress_pct >= 0 AND progress_pct <= 100),
    INDEX idx_action_conf (conference_id),
    INDEX idx_action_doc (outcome_doc_id),
    INDEX idx_action_risk_status (risk_level, status),
    INDEX idx_action_due_date (due_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='外交成果落实行动与履约追踪表';

-- ----------------------------------------------------------------------------
-- 9. 全链路操作审计日志表
-- ----------------------------------------------------------------------------
CREATE TABLE audit_logs (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    entity_type     VARCHAR(40) NOT NULL COMMENT '实体类型：action_item/conference/ai_parser/risk_scan',
    entity_id       INT DEFAULT NULL COMMENT '关联实体ID',
    action_type     VARCHAR(40) NOT NULL COMMENT '动作类型：CREATE/UPDATE_PROGRESS/AI_INGEST/RISK_SCAN/IMPORT',
    actor_username  VARCHAR(64) NOT NULL DEFAULT 'system' COMMENT '操作人用户名',
    old_value       VARCHAR(255) DEFAULT NULL COMMENT '变更前关键值',
    new_value       VARCHAR(255) DEFAULT NULL COMMENT '变更后关键值',
    detail          TEXT COMMENT '详细审计说明',
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_audit_entity (entity_type, entity_id),
    INDEX idx_audit_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='全链路操作审计日志表';

-- ============================================================================
-- 双触发器 (Triggers)
-- ============================================================================
DELIMITER $$

-- 触发器 1：行动进度更新前自动联动状态与红黄绿灯风险等级
DROP TRIGGER IF EXISTS trg_action_before_update$$
CREATE TRIGGER trg_action_before_update
BEFORE UPDATE ON action_items
FOR EACH ROW
BEGIN
    IF NEW.progress_pct >= 100 THEN
        SET NEW.progress_pct = 100;
        SET NEW.status = 'completed';
        SET NEW.risk_level = 'green';
    ELSEIF NEW.due_date < CURDATE() THEN
        SET NEW.status = 'delayed';
        SET NEW.risk_level = 'red';
    ELSEIF DATEDIFF(NEW.due_date, CURDATE()) <= 30 AND NEW.progress_pct < 60 THEN
        SET NEW.status = 'in_progress';
        SET NEW.risk_level = 'red';
    ELSEIF DATEDIFF(NEW.due_date, CURDATE()) <= 90 AND NEW.progress_pct < 80 THEN
        SET NEW.status = IF(NEW.progress_pct = 0, 'not_started', 'in_progress');
        SET NEW.risk_level = 'yellow';
    ELSE
        SET NEW.status = IF(NEW.progress_pct = 0, 'not_started', 'in_progress');
        SET NEW.risk_level = 'green';
    END IF;
END$$

-- 触发器 2：行动进度/状态/风险变更后自动写入审计日志
DROP TRIGGER IF EXISTS trg_action_after_update$$
CREATE TRIGGER trg_action_after_update
AFTER UPDATE ON action_items
FOR EACH ROW
BEGIN
    IF OLD.progress_pct <> NEW.progress_pct
       OR OLD.status <> NEW.status
       OR OLD.risk_level <> NEW.risk_level THEN
        INSERT INTO audit_logs (
            entity_type, entity_id, action_type, actor_username,
            old_value, new_value, detail
        ) VALUES (
            'action_item',
            NEW.id,
            'UPDATE_PROGRESS',
            NEW.last_updated_by,
            CONCAT('progress=', OLD.progress_pct, '%, status=', OLD.status, ', risk=', OLD.risk_level),
            CONCAT('progress=', NEW.progress_pct, '%, status=', NEW.status, ', risk=', NEW.risk_level),
            CONCAT('触发器自动记录：行动项 [', NEW.code, '] ', NEW.title, ' 履约进度由 ', OLD.progress_pct, '% 更新为 ', NEW.progress_pct, '%，当前风险灯：', NEW.risk_level)
        );
    END IF;
END$$

DELIMITER ;

-- ============================================================================
-- 3 个业务分析视图 (Views)
-- ============================================================================

-- 视图 1：全球会议主办热力与履约统计视图
CREATE OR REPLACE VIEW v_global_conference_heatmap AS
SELECT
    co.id AS country_id,
    co.iso_code,
    co.name_zh,
    co.name_en,
    co.map_name,
    co.region,
    co.longitude,
    co.latitude,
    COUNT(DISTINCT c.id) AS conference_count,
    COUNT(DISTINCT od.id) AS outcome_doc_count,
    COUNT(DISTINCT ai.id) AS action_count,
    ROUND(COALESCE(AVG(ai.progress_pct), 0), 1) AS avg_progress_pct
FROM countries co
LEFT JOIN conferences c ON c.host_country_id = co.id
LEFT JOIN outcome_docs od ON od.conference_id = c.id
LEFT JOIN action_items ai ON ai.conference_id = c.id
GROUP BY co.id, co.iso_code, co.name_zh, co.name_en, co.map_name, co.region, co.longitude, co.latitude;

-- 视图 2：多边机制五维量化评估视图 (0-100 标准化指标)
CREATE OR REPLACE VIEW v_mechanism_radar_metrics AS
SELECT
    m.id AS mechanism_id,
    m.code AS mechanism_code,
    m.name AS mechanism_name,
    m.category,
    COUNT(DISTINCT c.id) AS conference_count,
    COUNT(DISTINCT a.id) AS agenda_count,
    COUNT(DISTINCT od.id) AS doc_count,
    COUNT(DISTINCT ai.id) AS action_count,
    COUNT(DISTINCT cp.country_id) AS participant_country_count,
    -- 维度1：议题覆盖度 (按不同治理领域数折算，最高100)
    LEAST(100, ROUND(COUNT(DISTINCT a.domain) * 18 + COUNT(DISTINCT a.id) * 4, 1)) AS score_agenda_coverage,
    -- 维度2：成果产出率 (场均成果文件折算，最高100)
    LEAST(100, ROUND(COALESCE(COUNT(DISTINCT od.id) / NULLIF(COUNT(DISTINCT c.id), 0), 0) * 38 + 20, 1)) AS score_outcome_output,
    -- 维度3：行动履约率 (平均完成进度)
    ROUND(COALESCE(AVG(ai.progress_pct), 0), 1) AS score_action_fulfillment,
    -- 维度4：参与广度 (参会国覆盖规模)
    LEAST(100, ROUND(COUNT(DISTINCT cp.country_id) * 6.5 + 15, 1)) AS score_participation_breadth,
    -- 维度5：风险可控度 (非红灯行动占比)
    ROUND(
        COALESCE(
            100 - (SUM(CASE WHEN ai.risk_level = 'red' THEN 1 ELSE 0 END) * 100.0 / NULLIF(COUNT(ai.id), 0)),
            100
        ),
        1
    ) AS score_risk_control
FROM mechanisms m
LEFT JOIN conferences c ON c.mechanism_id = m.id
LEFT JOIN conference_participants cp ON cp.conference_id = c.id
LEFT JOIN agendas a ON a.conference_id = c.id
LEFT JOIN outcome_docs od ON od.conference_id = c.id
LEFT JOIN action_items ai ON ai.conference_id = c.id
GROUP BY m.id, m.code, m.name, m.category;

-- 视图 3：红黄绿灯行动风险全景视图
CREATE OR REPLACE VIEW v_action_risk_overview AS
SELECT
    ai.id AS action_id,
    ai.code AS action_code,
    ai.title AS action_title,
    ai.lead_agency,
    ai.due_date,
    DATEDIFF(ai.due_date, CURDATE()) AS days_remaining,
    ai.progress_pct,
    ai.status,
    ai.risk_level,
    ai.last_updated_by,
    ai.updated_at,
    c.id AS conference_id,
    c.title AS conference_title,
    c.year AS conference_year,
    m.code AS mechanism_code,
    m.name AS mechanism_name,
    od.title AS outcome_doc_title
FROM action_items ai
JOIN conferences c ON c.id = ai.conference_id
JOIN mechanisms m ON m.id = c.mechanism_id
JOIN outcome_docs od ON od.id = ai.outcome_doc_id;

-- ============================================================================
-- 存储过程：一键全量风险巡检与状态刷新 (sp_refresh_action_risks)
-- ============================================================================
DELIMITER $$

DROP PROCEDURE IF EXISTS sp_refresh_action_risks$$
CREATE PROCEDURE sp_refresh_action_risks(IN p_actor VARCHAR(64))
BEGIN
    DECLARE v_red_count INT DEFAULT 0;
    DECLARE v_yellow_count INT DEFAULT 0;
    DECLARE v_green_count INT DEFAULT 0;
    DECLARE v_total_count INT DEFAULT 0;

    -- 按最新日期与进度批量重算风险等级与执行状态
    UPDATE action_items
    SET
        status = CASE
            WHEN progress_pct >= 100 THEN 'completed'
            WHEN due_date < CURDATE() THEN 'delayed'
            WHEN progress_pct = 0 THEN 'not_started'
            ELSE 'in_progress'
        END,
        risk_level = CASE
            WHEN progress_pct >= 100 THEN 'green'
            WHEN due_date < CURDATE() THEN 'red'
            WHEN DATEDIFF(due_date, CURDATE()) <= 30 AND progress_pct < 60 THEN 'red'
            WHEN DATEDIFF(due_date, CURDATE()) <= 90 AND progress_pct < 80 THEN 'yellow'
            ELSE 'green'
        END,
        last_updated_by = COALESCE(NULLIF(p_actor, ''), 'system');

    SELECT
        COUNT(*),
        SUM(CASE WHEN risk_level = 'red' THEN 1 ELSE 0 END),
        SUM(CASE WHEN risk_level = 'yellow' THEN 1 ELSE 0 END),
        SUM(CASE WHEN risk_level = 'green' THEN 1 ELSE 0 END)
    INTO v_total_count, v_red_count, v_yellow_count, v_green_count
    FROM action_items;

    INSERT INTO audit_logs (
        entity_type, entity_id, action_type, actor_username,
        old_value, new_value, detail
    ) VALUES (
        'risk_scan',
        NULL,
        'RISK_SCAN',
        COALESCE(NULLIF(p_actor, ''), 'system'),
        NULL,
        CONCAT('red=', v_red_count, ', yellow=', v_yellow_count, ', green=', v_green_count),
        CONCAT('存储过程 sp_refresh_action_risks 巡检完成：共扫描 ', v_total_count, ' 项行动，红灯 ', v_red_count, ' 项、黄灯 ', v_yellow_count, ' 项、绿灯 ', v_green_count, ' 项。')
    );

    SELECT
        v_total_count AS total_scanned,
        v_red_count AS red_count,
        v_yellow_count AS yellow_count,
        v_green_count AS green_count;
END$$

DELIMITER ;

SET FOREIGN_KEY_CHECKS = 1;
