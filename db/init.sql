-- ============================================================================
-- 多边外交视角下国际会议与外交活动管理系统 V3.0
-- MySQL 8.0+ 建库脚本：16 张表 / 2 个函数 / 9 个触发器 / 5 个视图 / 1 个存储过程 / 1 个定时事件
--
-- 设计原则
--   1. 所有基本表满足 BCNF：能由其他列推出的值一律不落表，改由视图实时计算
--      - 会议年份由 start_date 推出；行动状态与风险灯由 进度 + 截止日 + 当天日期 推出
--      - 成果文件只存 agenda_id，行动只存 outcome_doc_id，所属会议沿外键向上取得
--      - 机制成员关系、牵头机构分别独立成表
--   2. 完整性约束写在数据库里：主键 / 外键 / 非空 / 唯一 / CHECK / ENUM / 触发器
--
-- 执行顺序：init.sql -> seed.sql（Navicat 可直接“运行 SQL 文件”）
-- 注意：脚本会删除并重建 diplomacy_db 中的同名表
-- ============================================================================

SET NAMES utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE DATABASE IF NOT EXISTS diplomacy_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE diplomacy_db;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS risk_alerts;
DROP TABLE IF EXISTS outcome_initiatives;
DROP TABLE IF EXISTS initiatives;
DROP TABLE IF EXISTS activity_countries;
DROP TABLE IF EXISTS conference_activities;
DROP TABLE IF EXISTS audit_logs;
DROP TABLE IF EXISTS action_items;
DROP TABLE IF EXISTS outcome_docs;
DROP TABLE IF EXISTS agendas;
DROP TABLE IF EXISTS conference_participants;
DROP TABLE IF EXISTS conferences;
DROP TABLE IF EXISTS mechanism_members;
DROP TABLE IF EXISTS organizations;
DROP TABLE IF EXISTS countries;
DROP TABLE IF EXISTS mechanisms;
DROP TABLE IF EXISTS users;
SET FOREIGN_KEY_CHECKS = 1;

-- ============================================================================
-- 一、基础资料
-- ============================================================================

-- 1. 系统用户（RBAC 三角色）
CREATE TABLE users (
    id              INT          NOT NULL AUTO_INCREMENT,
    username        VARCHAR(64)  NOT NULL COMMENT '登录用户名',
    full_name       VARCHAR(100) NOT NULL COMMENT '姓名或职务',
    email           VARCHAR(120) NOT NULL COMMENT '邮箱',
    hashed_password VARCHAR(255) NOT NULL COMMENT 'PBKDF2-SHA256 加盐哈希',
    role            ENUM('admin', 'diplomat', 'analyst') NOT NULL DEFAULT 'analyst' COMMENT '角色',
    department      VARCHAR(120) NOT NULL DEFAULT '多边外交司' COMMENT '所属部门',
    is_active       TINYINT      NOT NULL DEFAULT 1 COMMENT '是否启用',
    created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_users_username (username),
    UNIQUE KEY uk_users_email (email),
    CONSTRAINT chk_users_active CHECK (is_active IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统用户';

-- 2. 多边机制
CREATE TABLE mechanisms (
    id           INT          NOT NULL AUTO_INCREMENT,
    code         VARCHAR(32)  NOT NULL COMMENT '机制代码，如 G20',
    name         VARCHAR(120) NOT NULL COMMENT '中文名称',
    full_name    VARCHAR(255) NOT NULL COMMENT '英文全称',
    category     VARCHAR(64)  NOT NULL COMMENT '类别',
    founded_year SMALLINT     NULL COMMENT '成立年份',
    headquarters VARCHAR(120) NULL COMMENT '秘书处所在地，无常设机构为空',
    description  TEXT         NULL COMMENT '定位与职能',
    created_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_mechanisms_code (code),
    KEY idx_mechanisms_category (category),
    CONSTRAINT chk_mechanisms_year CHECK (founded_year IS NULL OR founded_year BETWEEN 1900 AND 2100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='多边机制';

-- 3. 国家
CREATE TABLE countries (
    id        INT           NOT NULL AUTO_INCREMENT,
    iso_code  CHAR(3)       NOT NULL COMMENT 'ISO 3166-1 三位代码',
    name_zh   VARCHAR(80)   NOT NULL COMMENT '中文名',
    name_en   VARCHAR(100)  NOT NULL COMMENT '英文名',
    map_name  VARCHAR(100)  NOT NULL COMMENT '与离线地图匹配的名称',
    region    VARCHAR(64)   NOT NULL COMMENT '所在区域',
    longitude DECIMAL(9, 4) NOT NULL COMMENT '经度',
    latitude  DECIMAL(9, 4) NOT NULL COMMENT '纬度',
    PRIMARY KEY (id),
    UNIQUE KEY uk_countries_iso (iso_code),
    UNIQUE KEY uk_countries_name_zh (name_zh),
    KEY idx_countries_region (region),
    CONSTRAINT chk_countries_lng CHECK (longitude BETWEEN -180 AND 180),
    CONSTRAINT chk_countries_lat CHECK (latitude BETWEEN -90 AND 90)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='国家';

-- 4. 机制成员（机制与国家多对多，取代原国家表中的 is_g20 / is_brics 等标志列）
CREATE TABLE mechanism_members (
    mechanism_id INT NOT NULL,
    country_id   INT NOT NULL,
    PRIMARY KEY (mechanism_id, country_id),
    KEY idx_members_country (country_id),
    CONSTRAINT fk_members_mechanism FOREIGN KEY (mechanism_id) REFERENCES mechanisms (id) ON DELETE CASCADE,
    CONSTRAINT fk_members_country   FOREIGN KEY (country_id)   REFERENCES countries (id)  ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='多边机制成员国';

-- 5. 牵头机构
CREATE TABLE organizations (
    id   INT          NOT NULL AUTO_INCREMENT,
    name VARCHAR(120) NOT NULL COMMENT '机构名称',
    PRIMARY KEY (id),
    UNIQUE KEY uk_organizations_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='落实行动牵头机构';

-- ============================================================================
-- 二、会议与外交活动
-- ============================================================================

-- 6. 国际会议。东道国只在此处记录一次，参会国表不再重复标记
CREATE TABLE conferences (
    id              INT          NOT NULL AUTO_INCREMENT,
    mechanism_id    INT          NOT NULL COMMENT '所属机制',
    code            VARCHAR(64)  NOT NULL COMMENT '会议编号',
    title           VARCHAR(200) NOT NULL COMMENT '会议全称',
    theme           VARCHAR(255) NOT NULL DEFAULT '' COMMENT '会议主题',
    host_country_id INT          NOT NULL COMMENT '东道国',
    host_city       VARCHAR(100) NOT NULL COMMENT '举办城市',
    start_date      DATE         NOT NULL COMMENT '开始日期',
    end_date        DATE         NOT NULL COMMENT '结束日期',
    status          ENUM('planned', 'ongoing', 'concluded') NOT NULL DEFAULT 'planned' COMMENT '筹备中/进行中/已闭幕',
    level           ENUM('summit', 'ministerial', 'senior_official', 'working_group') NOT NULL DEFAULT 'summit' COMMENT '会议级别',
    summary         TEXT         NULL COMMENT '会议摘要',
    created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_conferences_code (code),
    KEY idx_conferences_mechanism_date (mechanism_id, start_date),
    KEY idx_conferences_start_date (start_date),
    KEY idx_conferences_host (host_country_id),
    CONSTRAINT fk_conferences_mechanism FOREIGN KEY (mechanism_id)    REFERENCES mechanisms (id) ON DELETE RESTRICT,
    CONSTRAINT fk_conferences_host      FOREIGN KEY (host_country_id) REFERENCES countries (id)  ON DELETE RESTRICT,
    CONSTRAINT chk_conferences_dates CHECK (end_date >= start_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='国际会议';

-- 7. 参会国（会议与国家多对多）
CREATE TABLE conference_participants (
    conference_id    INT         NOT NULL,
    country_id       INT         NOT NULL,
    role_type        ENUM('member', 'guest', 'observer') NOT NULL DEFAULT 'member' COMMENT '参会身份',
    delegation_level VARCHAR(64) NOT NULL DEFAULT '代表团' COMMENT '代表团级别',
    PRIMARY KEY (conference_id, country_id),
    KEY idx_participants_country (country_id),
    CONSTRAINT fk_participants_conference FOREIGN KEY (conference_id) REFERENCES conferences (id) ON DELETE CASCADE,
    CONSTRAINT fk_participants_country    FOREIGN KEY (country_id)    REFERENCES countries (id)   ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='会议参会国';

-- 8. 外交活动（会议期间及筹备阶段的日程）
CREATE TABLE conference_activities (
    id            INT          NOT NULL AUTO_INCREMENT,
    conference_id INT          NOT NULL COMMENT '所属会议',
    title         VARCHAR(200) NOT NULL COMMENT '活动名称',
    activity_type ENUM('plenary', 'bilateral', 'side_event', 'signing', 'preparatory') NOT NULL DEFAULT 'plenary' COMMENT '全体会议/双边会见/边会/签署仪式/筹备协调',
    venue         VARCHAR(120) NOT NULL COMMENT '地点',
    start_time    DATETIME     NOT NULL COMMENT '开始时间',
    end_time      DATETIME     NOT NULL COMMENT '结束时间',
    status        ENUM('planned', 'confirmed', 'completed', 'cancelled') NOT NULL DEFAULT 'planned' COMMENT '待确认/已确认/已完成/已取消',
    owner_id      INT          NULL COMMENT '协调负责人',
    remark        VARCHAR(255) NULL COMMENT '协调事项',
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_activities_conference_time (conference_id, start_time),
    KEY idx_activities_owner (owner_id),
    CONSTRAINT fk_activities_conference FOREIGN KEY (conference_id) REFERENCES conferences (id) ON DELETE CASCADE,
    CONSTRAINT fk_activities_owner      FOREIGN KEY (owner_id)      REFERENCES users (id)       ON DELETE SET NULL,
    CONSTRAINT chk_activities_time CHECK (end_time > start_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='外交活动';

-- 9. 活动参与国（活动与国家多对多）
CREATE TABLE activity_countries (
    activity_id INT NOT NULL,
    country_id  INT NOT NULL,
    PRIMARY KEY (activity_id, country_id),
    KEY idx_activity_countries_country (country_id),
    CONSTRAINT fk_activity_countries_activity FOREIGN KEY (activity_id) REFERENCES conference_activities (id) ON DELETE CASCADE,
    CONSTRAINT fk_activity_countries_country  FOREIGN KEY (country_id)  REFERENCES countries (id)             ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='外交活动参与国';

-- ============================================================================
-- 三、议题 -> 成果文件 -> 落实行动
-- ============================================================================

-- 10. 核心议题
CREATE TABLE agendas (
    id            INT          NOT NULL AUTO_INCREMENT,
    conference_id INT          NOT NULL COMMENT '所属会议',
    code          VARCHAR(64)  NOT NULL COMMENT '议题编号，会议内唯一',
    title         VARCHAR(200) NOT NULL COMMENT '议题名称',
    domain        ENUM('气候能源', '数字AI', '贸易金融', '粮食安全', '和平安全', '发展合作') NOT NULL COMMENT '治理领域',
    priority      ENUM('high', 'medium', 'low') NOT NULL DEFAULT 'high' COMMENT '优先级',
    description   TEXT         NULL COMMENT '讨论要点',
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_agendas_conference_code (conference_id, code),
    KEY idx_agendas_domain (domain),
    CONSTRAINT fk_agendas_conference FOREIGN KEY (conference_id) REFERENCES conferences (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='核心议题';

-- 11. 成果文件。所属会议 = 所属议题的会议，不重复存储
CREATE TABLE outcome_docs (
    id            INT          NOT NULL AUTO_INCREMENT,
    agenda_id     INT          NOT NULL COMMENT '主责议题',
    doc_no        VARCHAR(64)  NOT NULL COMMENT '系统登记文号',
    title         VARCHAR(240) NOT NULL COMMENT '文件标题',
    doc_type      ENUM('declaration', 'communique', 'action_plan', 'treaty', 'initiative', 'decision') NOT NULL DEFAULT 'declaration' COMMENT '宣言/公报/行动计划/条约/倡议/决定',
    adopted_date  DATE         NOT NULL COMMENT '通过日期',
    binding_level ENUM('legally_binding', 'politically_binding', 'voluntary') NOT NULL DEFAULT 'politically_binding' COMMENT '约束力',
    summary       TEXT         NULL COMMENT '核心承诺',
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_outcome_docs_no (doc_no),
    KEY idx_outcome_docs_agenda (agenda_id),
    KEY idx_outcome_docs_date (adopted_date),
    CONSTRAINT fk_outcome_docs_agenda FOREIGN KEY (agenda_id) REFERENCES agendas (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='成果文件';

-- 12. 落实行动。状态与风险灯由 v_action_risk_overview 实时计算，不落表
CREATE TABLE action_items (
    id                INT          NOT NULL AUTO_INCREMENT,
    outcome_doc_id    INT          NOT NULL COMMENT '来源成果文件',
    code              VARCHAR(64)  NOT NULL COMMENT '行动编号，成果文件内唯一',
    title             VARCHAR(240) NOT NULL COMMENT '行动内容',
    lead_org_id       INT          NOT NULL COMMENT '牵头机构',
    target_country_id INT          NULL COMMENT '重点协作国',
    due_date          DATE         NOT NULL COMMENT '截止日期',
    progress_pct      TINYINT      NOT NULL DEFAULT 0 COMMENT '履约进度 0-100',
    progress_note     VARCHAR(255) NULL COMMENT '最近一次进展说明',
    updated_by        INT          NULL COMMENT '最后更新人',
    updated_at        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_action_items_doc_code (outcome_doc_id, code),
    KEY idx_action_items_due (due_date, progress_pct),
    KEY idx_action_items_org (lead_org_id),
    KEY idx_action_items_country (target_country_id),
    KEY idx_action_items_user (updated_by),
    CONSTRAINT fk_action_items_doc     FOREIGN KEY (outcome_doc_id)    REFERENCES outcome_docs (id)  ON DELETE CASCADE,
    CONSTRAINT fk_action_items_org     FOREIGN KEY (lead_org_id)       REFERENCES organizations (id) ON DELETE RESTRICT,
    CONSTRAINT fk_action_items_country FOREIGN KEY (target_country_id) REFERENCES countries (id)     ON DELETE SET NULL,
    CONSTRAINT fk_action_items_user    FOREIGN KEY (updated_by)        REFERENCES users (id)         ON DELETE SET NULL,
    CONSTRAINT chk_action_items_progress CHECK (progress_pct BETWEEN 0 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='落实行动';

-- 13. 风险预警单。handled_at 为空即待处置
CREATE TABLE risk_alerts (
    id          INT          NOT NULL AUTO_INCREMENT,
    action_id   INT          NOT NULL COMMENT '触发预警的行动',
    risk_level  ENUM('yellow', 'red') NOT NULL COMMENT '预警级别',
    reason      VARCHAR(255) NOT NULL COMMENT '触发时的情况',
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '触发时间',
    handled_at  DATETIME     NULL COMMENT '处置时间',
    handled_by  INT          NULL COMMENT '处置人，系统自动解除时为空',
    handle_note VARCHAR(255) NULL COMMENT '处置意见',
    PRIMARY KEY (id),
    KEY idx_risk_alerts_action (action_id, handled_at),
    KEY idx_risk_alerts_user (handled_by),
    CONSTRAINT fk_risk_alerts_action FOREIGN KEY (action_id)  REFERENCES action_items (id) ON DELETE CASCADE,
    CONSTRAINT fk_risk_alerts_user   FOREIGN KEY (handled_by) REFERENCES users (id)        ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='风险预警单';

-- ============================================================================
-- 四、中国方案（思政主题）与审计
-- ============================================================================

-- 14. 中国理念与全球倡议
CREATE TABLE initiatives (
    id            INT          NOT NULL AUTO_INCREMENT,
    code          VARCHAR(16)  NOT NULL COMMENT '代码，如 GDI',
    name          VARCHAR(80)  NOT NULL COMMENT '名称',
    proposed_date DATE         NOT NULL COMMENT '提出日期',
    occasion      VARCHAR(160) NOT NULL COMMENT '提出场合',
    core_idea     VARCHAR(255) NOT NULL COMMENT '核心主张',
    PRIMARY KEY (id),
    UNIQUE KEY uk_initiatives_code (code),
    UNIQUE KEY uk_initiatives_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='中国理念与全球倡议';

-- 15. 成果文件与中国方案的关联（多对多）
CREATE TABLE outcome_initiatives (
    outcome_doc_id INT NOT NULL,
    initiative_id  INT NOT NULL,
    relation_type  ENUM('explicit', 'aligned') NOT NULL DEFAULT 'aligned' COMMENT 'explicit=文件写入或由中方发起；aligned=理念契合（课程标注）',
    PRIMARY KEY (outcome_doc_id, initiative_id),
    KEY idx_outcome_initiatives_initiative (initiative_id),
    CONSTRAINT fk_outcome_initiatives_doc        FOREIGN KEY (outcome_doc_id) REFERENCES outcome_docs (id) ON DELETE CASCADE,
    CONSTRAINT fk_outcome_initiatives_initiative FOREIGN KEY (initiative_id)  REFERENCES initiatives (id)  ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='成果文件与中国方案关联';

-- 16. 审计日志。操作人按当时的用户名留痕，不随用户表变动，只增不改
CREATE TABLE audit_logs (
    id             BIGINT       NOT NULL AUTO_INCREMENT,
    entity_type    VARCHAR(40)  NOT NULL COMMENT '对象类型',
    entity_id      INT          NULL COMMENT '对象编号',
    action_type    VARCHAR(40)  NOT NULL COMMENT '动作类型',
    actor_username VARCHAR(64)  NOT NULL DEFAULT 'system' COMMENT '操作人',
    old_value      VARCHAR(255) NULL COMMENT '变更前',
    new_value      VARCHAR(255) NULL COMMENT '变更后',
    detail         TEXT         NULL COMMENT '说明',
    created_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_audit_logs_entity (entity_type, entity_id),
    KEY idx_audit_logs_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='操作审计日志';

-- ============================================================================
-- 五、函数：状态与风险灯的唯一判定规则，视图、触发器、存储过程共用
-- ============================================================================
DELIMITER $$

DROP FUNCTION IF EXISTS fn_action_status$$
CREATE FUNCTION fn_action_status(p_progress INT, p_due DATE, p_today DATE)
RETURNS VARCHAR(16) CHARSET utf8mb4 COLLATE utf8mb4_unicode_ci
DETERMINISTIC NO SQL
BEGIN
    IF p_progress >= 100 THEN RETURN 'completed'; END IF;
    IF p_due < p_today THEN RETURN 'delayed'; END IF;
    IF p_progress = 0 THEN RETURN 'not_started'; END IF;
    RETURN 'in_progress';
END$$

-- 红灯：已逾期，或 30 天内到期且进度不足 60%；黄灯：90 天内到期且进度不足 80%
DROP FUNCTION IF EXISTS fn_risk_level$$
CREATE FUNCTION fn_risk_level(p_progress INT, p_due DATE, p_today DATE)
RETURNS VARCHAR(16) CHARSET utf8mb4 COLLATE utf8mb4_unicode_ci
DETERMINISTIC NO SQL
BEGIN
    DECLARE v_days INT DEFAULT DATEDIFF(p_due, p_today);
    IF p_progress >= 100 THEN RETURN 'green'; END IF;
    IF v_days < 0 THEN RETURN 'red'; END IF;
    IF v_days <= 30 AND p_progress < 60 THEN RETURN 'red'; END IF;
    IF v_days <= 90 AND p_progress < 80 THEN RETURN 'yellow'; END IF;
    RETURN 'green';
END$$

-- ============================================================================
-- 六、触发器
-- ============================================================================

-- 1-2 行动新增、进度变更自动留痕；风险转为绿灯时自动解除未处置预警
DROP TRIGGER IF EXISTS trg_action_after_insert$$
CREATE TRIGGER trg_action_after_insert
AFTER INSERT ON action_items
FOR EACH ROW
BEGIN
    INSERT INTO audit_logs (entity_type, entity_id, action_type, actor_username, new_value, detail)
    VALUES ('action_item', NEW.id, 'CREATE',
            COALESCE((SELECT username FROM users WHERE id = NEW.updated_by), 'system'),
            NEW.code,
            CONCAT('新增落实行动：', NEW.title));
END$$

DROP TRIGGER IF EXISTS trg_action_after_update$$
CREATE TRIGGER trg_action_after_update
AFTER UPDATE ON action_items
FOR EACH ROW
BEGIN
    DECLARE v_old_risk VARCHAR(16) CHARSET utf8mb4 COLLATE utf8mb4_unicode_ci;
    DECLARE v_new_risk VARCHAR(16) CHARSET utf8mb4 COLLATE utf8mb4_unicode_ci;
    IF OLD.progress_pct <> NEW.progress_pct OR OLD.due_date <> NEW.due_date THEN
        SET v_old_risk = fn_risk_level(OLD.progress_pct, OLD.due_date, CURDATE());
        SET v_new_risk = fn_risk_level(NEW.progress_pct, NEW.due_date, CURDATE());
        INSERT INTO audit_logs (entity_type, entity_id, action_type, actor_username, old_value, new_value, detail)
        VALUES ('action_item', NEW.id, 'UPDATE_PROGRESS',
                COALESCE((SELECT username FROM users WHERE id = NEW.updated_by), 'system'),
                CONCAT('progress=', OLD.progress_pct, '%, due=', OLD.due_date, ', risk=', v_old_risk),
                CONCAT('progress=', NEW.progress_pct, '%, due=', NEW.due_date, ', risk=', v_new_risk),
                CONCAT('行动 [', NEW.code, '] ', NEW.title, '：进度 ', OLD.progress_pct, '% → ', NEW.progress_pct, '%',
                       CASE WHEN COALESCE(NEW.progress_note, '') = '' THEN '' ELSE CONCAT('；', NEW.progress_note) END));
        IF v_new_risk = 'green' THEN
            UPDATE risk_alerts
               SET handled_at = NOW(), handle_note = '风险已转绿灯，系统自动解除'
             WHERE action_id = NEW.id AND handled_at IS NULL;
        END IF;
    END IF;
END$$

-- 3-4 同一会议、同一地点的活动时间不得重叠
DROP TRIGGER IF EXISTS trg_activity_before_insert$$
CREATE TRIGGER trg_activity_before_insert
BEFORE INSERT ON conference_activities
FOR EACH ROW
BEGIN
    IF NEW.status <> 'cancelled' AND EXISTS (
        SELECT 1 FROM conference_activities x
         WHERE x.conference_id = NEW.conference_id AND x.venue = NEW.venue AND x.status <> 'cancelled'
           AND x.start_time < NEW.end_time AND NEW.start_time < x.end_time
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该地点在此时段已有其他活动，请调整时间或地点';
    END IF;
END$$

DROP TRIGGER IF EXISTS trg_activity_before_update$$
CREATE TRIGGER trg_activity_before_update
BEFORE UPDATE ON conference_activities
FOR EACH ROW
BEGIN
    IF NEW.status <> 'cancelled' AND EXISTS (
        SELECT 1 FROM conference_activities x
         WHERE x.id <> NEW.id
           AND x.conference_id = NEW.conference_id AND x.venue = NEW.venue AND x.status <> 'cancelled'
           AND x.start_time < NEW.end_time AND NEW.start_time < x.end_time
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '该地点在此时段已有其他活动，请调整时间或地点';
    END IF;
END$$

-- 5 活动参与国必须先是该会议的参会国
DROP TRIGGER IF EXISTS trg_activity_country_before_insert$$
CREATE TRIGGER trg_activity_country_before_insert
BEFORE INSERT ON activity_countries
FOR EACH ROW
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM conference_activities x
          JOIN conference_participants p ON p.conference_id = x.conference_id
         WHERE x.id = NEW.activity_id AND p.country_id = NEW.country_id
    ) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '活动参与国必须是该会议的参会国';
    END IF;
END$$

-- 6-7 成果通过日期不得早于会议开始日期
DROP TRIGGER IF EXISTS trg_doc_before_insert$$
CREATE TRIGGER trg_doc_before_insert
BEFORE INSERT ON outcome_docs
FOR EACH ROW
BEGIN
    IF NEW.adopted_date < (SELECT c.start_date FROM agendas a JOIN conferences c ON c.id = a.conference_id WHERE a.id = NEW.agenda_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '成果文件通过日期不能早于会议开始日期';
    END IF;
END$$

DROP TRIGGER IF EXISTS trg_doc_before_update$$
CREATE TRIGGER trg_doc_before_update
BEFORE UPDATE ON outcome_docs
FOR EACH ROW
BEGIN
    IF NEW.adopted_date < (SELECT c.start_date FROM agendas a JOIN conferences c ON c.id = a.conference_id WHERE a.id = NEW.agenda_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '成果文件通过日期不能早于会议开始日期';
    END IF;
END$$

-- 8-9 审计日志只增不改
DROP TRIGGER IF EXISTS trg_audit_before_update$$
CREATE TRIGGER trg_audit_before_update
BEFORE UPDATE ON audit_logs
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '审计日志不允许修改';
END$$

DROP TRIGGER IF EXISTS trg_audit_before_delete$$
CREATE TRIGGER trg_audit_before_delete
BEFORE DELETE ON audit_logs
FOR EACH ROW
BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '审计日志不允许删除';
END$$

DELIMITER ;

-- ============================================================================
-- 七、视图
-- 统计一律“先分组、后连接”。若把议题、成果、行动、参会国直接连在一起再求平均，
-- 行数会成倍放大，结果失真。
-- ============================================================================

-- 视图 1：行动全景（会议 -> 议题 -> 成果 -> 行动 四级连接 + 实时状态与风险灯）
CREATE OR REPLACE VIEW v_action_risk_overview AS
SELECT
    ai.id                                                          AS action_id,
    ai.code                                                        AS action_code,
    ai.title                                                       AS action_title,
    org.name                                                       AS lead_agency,
    ai.due_date                                                    AS due_date,
    DATEDIFF(ai.due_date, CURDATE())                               AS days_remaining,
    ai.progress_pct                                                AS progress_pct,
    fn_action_status(ai.progress_pct, ai.due_date, CURDATE()) COLLATE utf8mb4_unicode_ci AS status,
    fn_risk_level(ai.progress_pct, ai.due_date, CURDATE()) COLLATE utf8mb4_unicode_ci    AS risk_level,
    COALESCE(u.username, 'system')                                 AS last_updated_by,
    ai.updated_at                                                  AS updated_at,
    od.id                                                          AS outcome_doc_id,
    od.title                                                       AS outcome_doc_title,
    ag.id                                                          AS agenda_id,
    ag.title                                                       AS agenda_title,
    ag.domain                                                      AS domain,
    c.id                                                           AS conference_id,
    c.title                                                        AS conference_title,
    YEAR(c.start_date)                                             AS conference_year,
    c.host_country_id                                              AS host_country_id,
    m.id                                                           AS mechanism_id,
    m.code                                                         AS mechanism_code,
    m.name                                                         AS mechanism_name
FROM action_items ai
JOIN organizations org ON org.id = ai.lead_org_id
JOIN outcome_docs od   ON od.id = ai.outcome_doc_id
JOIN agendas ag        ON ag.id = od.agenda_id
JOIN conferences c     ON c.id = ag.conference_id
JOIN mechanisms m      ON m.id = c.mechanism_id
LEFT JOIN users u      ON u.id = ai.updated_by;

-- 视图 2：会议汇总
CREATE OR REPLACE VIEW v_conference_summary AS
SELECT
    c.id                                  AS conference_id,
    c.mechanism_id                        AS mechanism_id,
    c.host_country_id                     AS host_country_id,
    YEAR(c.start_date)                    AS conference_year,
    COALESCE(g.agenda_count, 0)           AS agenda_count,
    COALESCE(d.doc_count, 0)              AS doc_count,
    COALESCE(a.action_count, 0)           AS action_count,
    COALESCE(a.progress_sum, 0)           AS progress_sum,
    COALESCE(a.red_count, 0)              AS red_count,
    COALESCE(p.participant_count, 0)      AS participant_count,
    ROUND(COALESCE(a.progress_sum * 1.0 / a.action_count, 0), 1) AS avg_progress_pct
FROM conferences c
LEFT JOIN (SELECT conference_id, COUNT(*) AS agenda_count FROM agendas GROUP BY conference_id) g
       ON g.conference_id = c.id
LEFT JOIN (SELECT ag.conference_id, COUNT(*) AS doc_count
             FROM outcome_docs od JOIN agendas ag ON ag.id = od.agenda_id GROUP BY ag.conference_id) d
       ON d.conference_id = c.id
LEFT JOIN (SELECT conference_id, COUNT(*) AS action_count, SUM(progress_pct) AS progress_sum,
                  SUM(CASE WHEN risk_level = 'red' THEN 1 ELSE 0 END) AS red_count
             FROM v_action_risk_overview GROUP BY conference_id) a
       ON a.conference_id = c.id
LEFT JOIN (SELECT conference_id, COUNT(*) AS participant_count FROM conference_participants GROUP BY conference_id) p
       ON p.conference_id = c.id;

-- 视图 3：主办国分布
CREATE OR REPLACE VIEW v_global_conference_heatmap AS
SELECT
    co.id AS country_id, co.iso_code, co.name_zh, co.name_en, co.map_name, co.region, co.longitude, co.latitude,
    COUNT(*)            AS conference_count,
    SUM(s.doc_count)    AS outcome_doc_count,
    SUM(s.action_count) AS action_count,
    ROUND(COALESCE(SUM(s.progress_sum) * 1.0 / NULLIF(SUM(s.action_count), 0), 0), 1) AS avg_progress_pct
FROM countries co
JOIN v_conference_summary s ON s.host_country_id = co.id
GROUP BY co.id, co.iso_code, co.name_zh, co.name_en, co.map_name, co.region, co.longitude, co.latitude;

-- 视图 4：机制五维评估（各项满分 100）
CREATE OR REPLACE VIEW v_mechanism_radar_metrics AS
SELECT
    m.id AS mechanism_id, m.code AS mechanism_code, m.name AS mechanism_name, m.category,
    COALESCE(s.conference_count, 0)  AS conference_count,
    COALESCE(g.agenda_count, 0)      AS agenda_count,
    COALESCE(s.doc_count, 0)         AS doc_count,
    COALESCE(s.action_count, 0)      AS action_count,
    COALESCE(s.red_count, 0)         AS red_count,
    COALESCE(p.country_count, 0)     AS participant_country_count,
    LEAST(100, ROUND(COALESCE(g.domain_count, 0) * 12 + COALESCE(g.agenda_count, 0) * 2.5, 1))    AS score_agenda_coverage,
    LEAST(100, ROUND(COALESCE(s.doc_count * 1.0 / NULLIF(s.conference_count, 0), 0) * 40, 1))     AS score_outcome_output,
    ROUND(COALESCE(s.progress_sum * 1.0 / NULLIF(s.action_count, 0), 0), 1)                       AS score_action_fulfillment,
    LEAST(100, ROUND(COALESCE(p.country_count, 0) * 4.0, 1))                                      AS score_participation_breadth,
    ROUND(COALESCE(100 - s.red_count * 100.0 / NULLIF(s.action_count, 0), 100), 1)                AS score_risk_control
FROM mechanisms m
LEFT JOIN (SELECT mechanism_id, COUNT(*) AS conference_count, SUM(doc_count) AS doc_count, SUM(action_count) AS action_count,
                  SUM(progress_sum) AS progress_sum, SUM(red_count) AS red_count
             FROM v_conference_summary GROUP BY mechanism_id) s
       ON s.mechanism_id = m.id
LEFT JOIN (SELECT c.mechanism_id, COUNT(*) AS agenda_count, COUNT(DISTINCT ag.domain) AS domain_count
             FROM agendas ag JOIN conferences c ON c.id = ag.conference_id GROUP BY c.mechanism_id) g
       ON g.mechanism_id = m.id
LEFT JOIN (SELECT c.mechanism_id, COUNT(DISTINCT cp.country_id) AS country_count
             FROM conference_participants cp JOIN conferences c ON c.id = cp.conference_id GROUP BY c.mechanism_id) p
       ON p.mechanism_id = m.id;

-- 视图 5：中国方案落地情况
CREATE OR REPLACE VIEW v_initiative_progress AS
SELECT
    i.id AS initiative_id, i.code, i.name, i.proposed_date, i.occasion, i.core_idea,
    COUNT(d.id)                              AS doc_count,
    COALESCE(SUM(CASE WHEN oi.relation_type = 'explicit' THEN 1 ELSE 0 END), 0) AS explicit_count,
    COUNT(DISTINCT ag.conference_id)         AS conference_count,
    COALESCE(SUM(x.action_count), 0)         AS action_count,
    ROUND(COALESCE(SUM(x.progress_sum) * 1.0 / NULLIF(SUM(x.action_count), 0), 0), 1) AS avg_progress_pct
FROM initiatives i
LEFT JOIN outcome_initiatives oi ON oi.initiative_id = i.id
LEFT JOIN outcome_docs d         ON d.id = oi.outcome_doc_id
LEFT JOIN agendas ag             ON ag.id = d.agenda_id
LEFT JOIN (SELECT outcome_doc_id, COUNT(*) AS action_count, SUM(progress_pct) AS progress_sum
             FROM action_items GROUP BY outcome_doc_id) x
       ON x.outcome_doc_id = d.id
GROUP BY i.id, i.code, i.name, i.proposed_date, i.occasion, i.core_idea;

-- ============================================================================
-- 八、存储过程与定时事件：风险巡检
-- ============================================================================
DELIMITER $$

DROP PROCEDURE IF EXISTS sp_refresh_action_risks$$
CREATE PROCEDURE sp_refresh_action_risks(IN p_actor VARCHAR(64) CHARSET utf8mb4 COLLATE utf8mb4_unicode_ci)
BEGIN
    DECLARE v_total, v_red, v_yellow, v_green, v_new, v_closed INT DEFAULT 0;

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    -- 1. 风险级别已变化的旧预警先解除
    UPDATE risk_alerts r
      JOIN v_action_risk_overview v ON v.action_id = r.action_id
       SET r.handled_at = NOW(), r.handle_note = '巡检时风险级别已变化，系统自动解除'
     WHERE r.handled_at IS NULL AND r.risk_level <> v.risk_level;
    SET v_closed = ROW_COUNT();

    -- 2. 为红灯、黄灯行动生成预警单；已有未处置预警，或 7 天内已人工处置过同级预警的不重复生成
    INSERT INTO risk_alerts (action_id, risk_level, reason)
    SELECT v.action_id, v.risk_level,
           CASE WHEN v.days_remaining < 0
                THEN CONCAT('已逾期 ', -v.days_remaining, ' 天，进度 ', v.progress_pct, '%')
                ELSE CONCAT('距截止 ', v.days_remaining, ' 天，进度仅 ', v.progress_pct, '%') END
      FROM v_action_risk_overview v
     WHERE v.risk_level IN ('red', 'yellow')
       AND NOT EXISTS (SELECT 1 FROM risk_alerts r
                        WHERE r.action_id = v.action_id
                          AND (r.handled_at IS NULL
                               OR (r.risk_level = v.risk_level AND r.handled_by IS NOT NULL
                                   AND r.handled_at > NOW() - INTERVAL 7 DAY)));
    SET v_new = ROW_COUNT();

    -- 3. 汇总并留痕
    SELECT COUNT(*),
           COALESCE(SUM(risk_level = 'red'), 0),
           COALESCE(SUM(risk_level = 'yellow'), 0),
           COALESCE(SUM(risk_level = 'green'), 0)
      INTO v_total, v_red, v_yellow, v_green
      FROM v_action_risk_overview;

    INSERT INTO audit_logs (entity_type, action_type, actor_username, new_value, detail)
    VALUES ('risk_scan', 'RISK_SCAN', COALESCE(NULLIF(p_actor, ''), 'system'),
            CONCAT('red=', v_red, ', yellow=', v_yellow, ', green=', v_green),
            CONCAT('风险巡检：共 ', v_total, ' 项行动，新增预警 ', v_new, ' 条，自动解除 ', v_closed, ' 条'));

    COMMIT;

    SELECT v_total AS total_scanned, v_red AS red_count, v_yellow AS yellow_count, v_green AS green_count,
           v_new AS new_alerts, v_closed AS closed_alerts;
END$$

DROP EVENT IF EXISTS ev_daily_risk_scan$$
CREATE EVENT ev_daily_risk_scan
ON SCHEDULE EVERY 1 DAY STARTS (CURRENT_DATE + INTERVAL 1 DAY + INTERVAL 1 HOUR)
COMMENT '每天 01:00 自动巡检'
DO CALL sp_refresh_action_risks('scheduler')$$

DELIMITER ;
