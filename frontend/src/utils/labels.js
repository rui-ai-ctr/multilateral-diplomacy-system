// 各页面共用的枚举中文名，取值与数据库 ENUM 一致
export const CONFERENCE_STATUS = { planned: '筹备中', ongoing: '进行中', concluded: '已闭幕' }
export const CONFERENCE_LEVEL = { summit: '领导人峰会', ministerial: '部长级', senior_official: '高官级', working_group: '工作组' }
export const PARTICIPANT_ROLE = { host: '东道国', member: '成员', guest: '嘉宾', observer: '观察员' }
export const DOMAINS = ['气候能源', '数字AI', '贸易金融', '粮食安全', '和平安全', '发展合作']
export const DOC_TYPES = { declaration: '宣言', communique: '公报', action_plan: '行动计划', treaty: '条约', initiative: '倡议', decision: '决定' }
export const BINDING_LEVELS = { politically_binding: '政治约束', legally_binding: '法律约束', voluntary: '自愿性' }
export const ACTIVITY_TYPES = { plenary: '全体会议', bilateral: '双边会见', side_event: '边会', signing: '签署仪式', preparatory: '筹备协调' }
export const ACTIVITY_STATUS = { planned: '待确认', confirmed: '已确认', completed: '已完成', cancelled: '已取消' }
