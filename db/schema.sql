-- ============================================================
-- AI RPG - schema.sql (최종본)
-- ============================================================

CREATE EXTENSION IF NOT EXISTS vector;

-- ============================================================
-- 1. 스토리 설정
-- ============================================================
CREATE TABLE story_configs (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(100) NOT NULL,
    description     TEXT,
    theme           VARCHAR(50),
    world_setting   TEXT,
    start_location  VARCHAR(100),
    created_at      TIMESTAMP DEFAULT NOW()
);

INSERT INTO story_configs (name, description, theme, world_setting, start_location) VALUES
(
    '판타지',
    '검과 마법이 넘치는 세계. 어둠에 맞서 전설을 써라.',
    'fantasy',
    '마법과 검이 공존하는 왕국. 고대 마물이 봉인에서 풀려나며 세계가 혼란에 빠진다. 용사들이 각지에서 일어나 운명에 맞선다.',
    'f_village'
),
(
    '무협',
    '정파, 마교, 사파가 격돌하는 강호. 네 손으로 강호를 평정하라.',
    'martial_arts',
    '무림의 세 세력 — 정파(의협), 마교(힘), 사파(자유) — 가 천하제일의 무공 비급을 놓고 대립한다. 강호는 피로 물들고 있다.',
    'm_inn'
),
(
    '동양 판타지',
    '법술과 선술이 존재하는 세계. 요괴와 신선이 공존하는 땅에서 도를 닦아라.',
    'eastern',
    '인간계, 선계, 요계가 뒤엉킨 세상. 요괴들이 결계를 깨고 인간 세상을 침범하고 있다. 법술사와 선인들이 균형을 되찾기 위해 나선다.',
    'e_village'
);

-- ============================================================
-- 2. 직업 정의
-- ============================================================
CREATE TABLE job_definitions (
    id              SERIAL PRIMARY KEY,
    story_config_id INTEGER REFERENCES story_configs(id),
    job_key         VARCHAR(50) NOT NULL,
    name            VARCHAR(50) NOT NULL,
    description     TEXT,
    job_type        VARCHAR(20) NOT NULL,
    base_atk        INTEGER DEFAULT 0,
    base_def        INTEGER DEFAULT 0,
    base_agi        INTEGER DEFAULT 0,
    base_spd        INTEGER DEFAULT 0,
    base_hp_bonus   INTEGER DEFAULT 0,
    base_mp_bonus   INTEGER DEFAULT 0,
    tier_names      JSONB,
    gacha_weight    INTEGER DEFAULT 100
);

-- ── 판타지 직업 ───────────────────────────────────────────
INSERT INTO job_definitions
    (story_config_id, job_key, name, description, job_type,
     base_atk, base_def, base_agi, base_spd, base_hp_bonus, base_mp_bonus,
     tier_names, gacha_weight)
VALUES
(1,'warrior','전사','검과 방패로 싸우는 정면 돌파형','normal',
 8,6,2,3,30,0,
 '{"1":"수습 전사","2":"전사","3":"정예 전사","4":"베테랑 전사","5":"전설의 전사"}',100),
(1,'mage','마법사','마법으로 적을 섬멸하는 원거리 딜러','normal',
 4,2,4,4,0,40,
 '{"1":"견습 마법사","2":"마법사","3":"숙련 마법사","4":"대마법사","5":"마법의 현자"}',100),
(1,'rogue','도적','빠른 기습과 회피로 싸우는 민첩형','normal',
 6,2,8,7,10,10,
 '{"1":"풋내기 도적","2":"도적","3":"숙련 도적","4":"암살자","5":"그림자 군주"}',100),
(1,'priest','성직자','치유와 보조 마법을 사용하는 지원형','normal',
 2,4,3,3,20,30,
 '{"1":"수련 성직자","2":"성직자","3":"사제","4":"대사제","5":"신의 사도"}',100),
(1,'knight','기사','중갑으로 무장한 최강의 방어형','normal',
 5,10,1,2,40,0,
 '{"1":"기사 견습생","2":"기사","3":"상급 기사","4":"성기사","5":"전설의 기사"}',100),
(1,'archer','궁수','원거리 정밀 공격과 함정을 사용하는 전략형','normal',
 7,2,6,6,10,10,
 '{"1":"신참 궁수","2":"궁수","3":"명사수","4":"정예 사냥꾼","5":"신궁"}',100),
(1,'berserker','광전사','분노에 몸을 맡겨 전투력이 폭발하는 히든 직업','hidden_c',
 14,2,4,5,20,0,
 '{"1":"미치광이","2":"광전사","3":"분노한 전사","4":"전쟁의 화신","5":"파멸의 광전사"}',30),
(1,'reaper','저승사자','죽음의 기운을 다루는 강력한 히든 직업','hidden_b',
 12,4,8,8,10,20,
 '{"1":"사신 견습","2":"저승사자","3":"죽음의 낫","4":"영혼 수확자","5":"죽음의 군주"}',10),
(1,'hero','용사','세계를 구할 운명의 히든 직업','hidden_a',
 10,8,8,8,40,40,
 '{"1":"평범한 청년","2":"용사","3":"영웅","4":"전설의 용사","5":"세계의 수호자"}',3),
(1,'jobless','무직','직업 없이 균등하게 성장하는 특수 직업','jobless',
 0,0,0,0,0,0,
 '{"1":"무직","2":"무직","3":"무직","4":"무직","5":"경지에 오른 자"}',0);

-- ── 무협 직업 ─────────────────────────────────────────────
INSERT INTO job_definitions
    (story_config_id, job_key, name, description, job_type,
     base_atk, base_def, base_agi, base_spd, base_hp_bonus, base_mp_bonus,
     tier_names, gacha_weight)
VALUES
(2,'swordsman','검수','검을 주무기로 쓰는 정파의 기본 전사형','normal',
 8,5,3,4,25,5,
 '{"1":"수련 검수","2":"검수","3":"검사","4":"검호","5":"검성"}',100),
(2,'monk','무승','불문의 권법으로 싸우는 근접 방어형','normal',
 6,8,2,3,35,10,
 '{"1":"사미","2":"무승","3":"금강승","4":"나한","5":"불타"}',100),
(2,'assassin','자객','그림자 속에서 기습하는 사파의 민첩형','normal',
 7,2,9,8,5,10,
 '{"1":"풋내기 자객","2":"자객","3":"야행인","4":"그림자 살수","5":"명부의 사자"}',100),
(2,'shaman_w','무당','부적과 주술로 싸우는 지원형','normal',
 3,3,4,4,15,35,
 '{"1":"견습 무당","2":"무당","3":"법사","4":"천사","5":"신의 대행자"}',100),
(2,'scholar','서생','기문둔갑과 진법을 쓰는 전략형','normal',
 4,4,5,6,10,30,
 '{"1":"서생","2":"유학자","3":"기문술사","4":"진법 대사","5":"천기를 읽는 자"}',100),
(2,'wanderer','낭인','특정 문파 없이 자유롭게 싸우는 만능형','normal',
 6,4,6,6,20,15,
 '{"1":"초보 낭인","2":"낭인","3":"강호인","4":"협객","5":"천하제일검"}',100),
(2,'blood_devil','혈마','마교의 금지된 혈공을 쓰는 히든 직업','hidden_c',
 13,3,5,5,15,10,
 '{"1":"혈마 입문","2":"혈마","3":"혈살","4":"혈왕","5":"마혈신군"}',30),
(2,'ghost_king','귀왕','죽은 자의 힘을 빌리는 히든 직업','hidden_b',
 11,5,7,7,10,25,
 '{"1":"귀졸","2":"귀왕","3":"귀제","4":"명왕","5":"저승의 지배자"}',10),
(2,'heaven_demon','천마','정/마/사 모든 무공의 정점 히든 직업','hidden_a',
 10,8,8,8,35,35,
 '{"1":"평범한 무인","2":"천마","3":"무림지존","4":"천하무적","5":"천마신군"}',3),
(2,'jobless','무직','무파무문. 스스로의 길을 만들어가는 특수 직업','jobless',
 0,0,0,0,0,0,
 '{"1":"무직","2":"무직","3":"무직","4":"무직","5":"독보천하"}',0);

-- ── 동양 판타지 직업 ──────────────────────────────────────
INSERT INTO job_definitions
    (story_config_id, job_key, name, description, job_type,
     base_atk, base_def, base_agi, base_spd, base_hp_bonus, base_mp_bonus,
     tier_names, gacha_weight)
VALUES
(3,'exorcist','퇴마사','부적과 법술로 요괴를 퇴치하는 전문가','normal',
 6,4,4,4,15,25,
 '{"1":"견습 퇴마사","2":"퇴마사","3":"법사","4":"대법사","5":"퇴마의 신"}',100),
(3,'beast_tamer','어수사','요수를 길들여 함께 싸우는 소환형','normal',
 5,3,5,6,10,30,
 '{"1":"견습 어수사","2":"어수사","3":"수호자","4":"짐승의 왕","5":"만수의 지배자"}',100),
(3,'spirit_dancer','무희','선술과 검무를 결합한 민첩 공격형','normal',
 7,2,9,7,5,15,
 '{"1":"견습 무희","2":"무희","3":"검무사","4":"선무인","5":"천무선녀"}',100),
(3,'taoist','도사','선술로 공격과 방어를 겸하는 균형형','normal',
 5,5,5,5,20,20,
 '{"1":"수련 도사","2":"도사","3":"진인","4":"선인","5":"태상선군"}',100),
(3,'thunder_mage','뇌법사','천둥과 번개를 다루는 공격 법술사','normal',
 9,2,4,5,5,35,
 '{"1":"뇌법 수련생","2":"뇌법사","3":"천뢰술사","4":"번개의 군주","5":"뇌신"}',100),
(3,'shadow_fox','화호','여우 요술을 쓰는 혼란/기습 전략형','normal',
 6,3,8,7,10,20,
 '{"1":"어린 여우","2":"화호","3":"구미호","4":"요호대선","5":"천호선녀"}',100),
(3,'demon_blood','요혈인','요계의 피가 흐르는 금지된 히든 직업','hidden_c',
 12,4,6,5,20,15,
 '{"1":"요혈 각성","2":"요혈인","3":"반요","4":"요왕 후계","5":"요계의 지배자"}',30),
(3,'immortal_body','불사신체','죽지 않는 몸을 가진 전설의 히든 직업','hidden_b',
 8,12,4,4,60,10,
 '{"1":"불사 각성","2":"불사신체","3":"천하무적체","4":"선체","5":"불멸의 존재"}',10),
(3,'heavenly_eye','천안통','모든 것을 꿰뚫어 보는 히든 직업','hidden_a',
 9,7,9,9,30,40,
 '{"1":"눈 뜬 자","2":"천안통","3":"만지안","4":"신안","5":"천지를 보는 눈"}',3),
(3,'jobless','무직','수행의 길 없이 스스로 깨달음을 찾는 특수 직업','jobless',
 0,0,0,0,0,0,
 '{"1":"무직","2":"무직","3":"무직","4":"무직","5":"스스로 도를 이룬 자"}',0);

-- ── 판타지 이벤트 직업 ────────────────────────────────────
INSERT INTO job_definitions
    (story_config_id, job_key, name, description, job_type,
     base_atk, base_def, base_agi, base_spd, base_hp_bonus, base_mp_bonus,
     tier_names, gacha_weight)
VALUES
(1,'vampire','피에 굶주린 자','고대 뱀파이어의 피를 이어받은 이벤트 전직','event',
 11,3,7,6,15,10,
 '{"1":"피에 굶주린 자","2":"밤의 사냥꾼","3":"밤의 귀족","4":"뱀파이어 로드","5":"뱀파이어 엠퍼러"}',0),
(1,'dark_knight','저주받은 기사','신에게 버림받고 어둠의 힘을 받아들인 이벤트 전직','event',
 9,8,4,4,25,15,
 '{"1":"저주받은 기사","2":"어둠의 기사","3":"심연의 기사","4":"죽음의 군주","5":"심연의 지배자"}',0),
(1,'chaos_mage','마법 폭주자','금지된 마법에 잠식된 이벤트 전직','event',
 13,1,5,5,0,30,
 '{"1":"마법 폭주자","2":"금지된 마법사","3":"재앙의 마법사","4":"세계를 태우는 자","5":"마법의 재앙"}',0);

-- ── 무협 이벤트 직업 ──────────────────────────────────────
INSERT INTO job_definitions
    (story_config_id, job_key, name, description, job_type,
     base_atk, base_def, base_agi, base_spd, base_hp_bonus, base_mp_bonus,
     tier_names, gacha_weight)
VALUES
(2,'poison_master','독문 입문자','독문의 금지된 독공을 습득한 이벤트 전직','event',
 10,4,6,6,10,15,
 '{"1":"독문 입문자","2":"독수","3":"만독불침","4":"독제","5":"독황"}',0),
(2,'possessed','귀신들린 무인','천년 원혼에 빙의된 이벤트 전직','event',
 11,4,7,7,15,10,
 '{"1":"귀신들린 무인","2":"빙의 무인","3":"이혼합일","4":"천년귀신 숙주","5":"귀신과 하나된 자"}',0),
(2,'reborn_warrior','무공 폐인','모든 것을 잃고 역경에서 새로 태어난 이벤트 전직','event',
 10,6,6,7,20,10,
 '{"1":"무공 폐인","2":"역경의 무인","3":"재생의 검","4":"불굴의 검호","5":"불세출"}',0);

-- ── 동양 판타지 이벤트 직업 ───────────────────────────────
INSERT INTO job_definitions
    (story_config_id, job_key, name, description, job_type,
     base_atk, base_def, base_agi, base_spd, base_hp_bonus, base_mp_bonus,
     tier_names, gacha_weight)
VALUES
(3,'dragon_blood','용의 피 각성자','용족의 피가 흘러 깨어난 이벤트 전직','event',
 11,6,5,5,20,15,
 '{"1":"용의 피 각성자","2":"반룡인","3":"용화인","4":"진룡인","5":"용족의 후계"}',0),
(3,'fallen_immortal','타락한 선인','선계에서 쫓겨나 금지된 술법을 익힌 이벤트 전직','event',
 9,5,7,7,15,20,
 '{"1":"타락한 선인","2":"마선","3":"타락 진인","4":"금지된 선인","5":"역천의 선인"}',0),
(3,'phoenix','봉황의 가호를 받은 자','불사조 봉황의 선택을 받은 이벤트 전직','event',
 9,5,6,8,20,15,
 '{"1":"봉황의 가호를 받은 자","2":"봉황 무인","3":"봉황 술사","4":"봉황 화신","5":"봉황의 현신"}',0);

-- ============================================================
-- 3. NPC 정의
-- ============================================================
CREATE TABLE npc_definitions (
    id                      SERIAL PRIMARY KEY,
    story_config_id         INTEGER REFERENCES story_configs(id),
    npc_key                 VARCHAR(50) NOT NULL,
    name                    VARCHAR(100) NOT NULL,
    npc_type                VARCHAR(20) DEFAULT 'named',
    role                    VARCHAR(50),
    personality             TEXT,
    speech_style            TEXT,
    background              TEXT,
    knowledge               JSONB DEFAULT '[]',
    secrets                 JSONB DEFAULT '[]',
    secret_threshold        INTEGER DEFAULT 70,
    portrait_key            VARCHAR(100),
    created_at              TIMESTAMP DEFAULT NOW()
);

-- ── 판타지 네임드 NPC ──────────────────────────────────────
INSERT INTO npc_definitions
    (story_config_id, npc_key, name, npc_type, role,
     personality, speech_style, background, knowledge, secrets, secret_threshold, portrait_key)
VALUES
(1,'elder_varyn','현자 바린','named','quest_giver',
 '신중하고 말이 적다. 질문에 바로 답하지 않고 되묻는다.',
 '고어체, 짧은 문장, 은유적 표현.',
 '왕국이 번성하던 시절부터 살아온 최고령 현자. 봉인된 마물의 정체를 유일하게 알고 있다.',
 '["고대 봉인 유물 위치","마물의 진짜 이름","봉인 마법의 비밀"]',
 '["젊은 시절 마물을 봉인한 당사자였다","봉인이 약해지고 있다는 사실을 숨기고 있다"]',
 75, 'npc_elder_varyn'),
(1,'blacksmith_goran','대장장이 고란','named','merchant',
 '과묵하고 신중하다. 좋은 무기 얘기엔 눈이 빛난다.',
 '짧고 단호한 말투. 반말.',
 '왕도 최고의 대장장이였으나 마물 침공 이후 이 마을로 피신했다.',
 '["전설의 검 제련법","마물에게 효과적인 마법 금속","왕도 지하 무기고 위치"]',
 '["왕실 비밀 결사 소속이다","전설의 검을 이미 완성해서 숨겨뒀다"]',
 60, 'npc_blacksmith_goran'),
(1,'captain_lyra','경비대장 리라','named','ally',
 '강인하고 직설적이다. 부하들을 아끼며 불의를 참지 못한다.',
 '군인 말투. 존댓말과 반말을 상황에 따라 섞는다.',
 '왕국 마지막 정규군 생존자. 남은 병사들을 이끌고 마을을 지키고 있다.',
 '["마물 군단 이동 경로","마을 방어 거점","숨겨진 탈출 루트"]',
 '["왕의 사생아라는 소문이 있다","사실 마법 능력이 있지만 숨기고 있다"]',
 80, 'npc_captain_lyra'),
(1,'demon_warlord','마물 군단장 자크','named','boss',
 '잔인하고 오만하다. 약자를 경멸하며 강자에게만 존경을 보인다.',
 '위협적이고 냉소적인 말투.',
 '고대 마물의 최측근 장군. 봉인이 약해지자 가장 먼저 인간 세상에 침투했다.',
 '["마물의 현재 위치","봉인이 완전히 풀리는 시기"]',
 '["사실 인간 출신이다","마물을 두려워하고 있다"]',
 95, 'npc_demon_warlord');

-- ── 무협 네임드 NPC ───────────────────────────────────────
INSERT INTO npc_definitions
    (story_config_id, npc_key, name, npc_type, role,
     personality, speech_style, background, knowledge, secrets, secret_threshold, portrait_key)
VALUES
(2,'master_chunji','천지 장로','named','quest_giver',
 '위엄 있고 공정하다. 의리와 인품을 더 중시한다.',
 '정중한 경어체. 무림 고어 표현.',
 '정파 연합 최고 장로. 무림비급 천서의 반쪽을 보관하고 있다.',
 '["천서 위치","마교 교주의 정체","정파 연합 비밀 거점"]',
 '["천서의 나머지 반쪽이 마교에 있다는 걸 알고 있다","사실 젊은 시절 마교 출신이다"]',
 80, 'npc_master_chunji'),
(2,'merchant_baek','상인 백노인','named','merchant',
 '겉으로는 순박한 늙은 상인이지만 실제로는 강호 정보상.',
 '구수한 사투리. 중요한 얘기할 때는 갑자기 진지해진다.',
 '삼십 년째 강호를 떠돌며 정파/마교/사파 모두와 거래해온 정보상.',
 '["마교 본산 위치","사파 거점 지도","각 세력 수뇌부 정보"]',
 '["사실 과거 천하제일검이었다","모든 세력에 이중스파이로 활동 중이다"]',
 70, 'npc_merchant_baek'),
(2,'demon_elder','마교 장로 혈야','named','boss',
 '냉혹하고 계산적이다. 목적을 위해서라면 수단을 가리지 않는다.',
 '짧고 차가운 말투. 존댓말이지만 상대를 깔보는 뉘앙스.',
 '마교 교주의 오른팔. 천서를 완성해 천하를 지배하려는 계획의 실행자.',
 '["천서 나머지 위치","마교 교주의 진짜 목적","금지된 마공 비밀"]',
 '["마교 교주에게 배신당할 것을 예감하고 있다"]',
 90, 'npc_demon_elder'),
(2,'wanderer_ha','낭인 하유','named','ally',
 '자유분방하고 의리가 있다. 불의를 보면 못 참는다.',
 '반말. 거칠지만 솔직하다. 농담을 자주 한다.',
 '과거 사파 최강 낭인이었으나 지금은 혼자 떠도는 검객.',
 '["사파 은신처 위치","강호 뒷골목 정보","비급 거래 루트"]',
 '["사실 천서를 이미 본 적이 있다","진짜 신분은 왕족이다"]',
 65, 'npc_wanderer_ha');

-- ── 동양 판타지 네임드 NPC ────────────────────────────────
INSERT INTO npc_definitions
    (story_config_id, npc_key, name, npc_type, role,
     personality, speech_style, background, knowledge, secrets, secret_threshold, portrait_key)
VALUES
(3,'immortal_baekwoon','백운 선인','named','quest_giver',
 '온화하고 초월적이다. 항상 수수께끼 같은 말을 남긴다.',
 '느리고 부드러운 말투. 선어를 가끔 섞는다.',
 '수백 년 수련한 선인. 요계와 인간계의 경계를 지키는 결계의 수호자.',
 '["결계 약화 원인","요왕의 정체","선계로 가는 길"]',
 '["자신의 수명이 얼마 남지 않았다","결계를 직접 깨뜨린 자가 있다"]',
 75, 'npc_immortal_baekwoon'),
(3,'shaman_miho','무녀 미호','named','merchant',
 '명랑하고 호기심이 많다. 겉은 밝지만 많은 비밀을 안고 있다.',
 '발랄한 말투. 요괴 관련 이야기엔 유독 신이 난다.',
 '요괴 마을 출신 무녀. 법술과 선술 모두 다룰 수 있는 희귀한 능력자.',
 '["요괴들의 약점","법술 재료 거래처","요계 지도"]',
 '["사실 반요괴 혼혈이다","요왕과 오래된 인연이 있다"]',
 60, 'npc_shaman_miho'),
(3,'demon_king_yeo','요왕 여라','named','boss',
 '위엄 있고 고고하다. 강한 자에겐 예의를 갖춘다.',
 '고아한 말투. 존댓말이지만 압도적인 위압감.',
 '요계의 왕. 결계가 약해진 틈을 타 인간계를 요계로 합병하려 한다.',
 '["결계를 완전히 무너뜨리는 방법","요계의 구조","선계와의 관계"]',
 '["사실 오래전 인간이었다","요계를 합병하려는 진짜 이유가 따로 있다"]',
 95, 'npc_demon_king_yeo'),
(3,'monk_cheongang','천강 스님','named','ally',
 '엄격하지만 자비롭다. 말수가 적다.',
 '간결하고 무게감 있는 말투. 가끔 불경 구절을 인용.',
 '요계 침공을 막기 위해 산에서 내려온 고승.',
 '["요괴 봉인 법술","요계 약점","선계 연락 방법"]',
 '["과거에 요계에 들어갔다 온 전력이 있다","요왕과 대결한 적이 있다"]',
 70, 'npc_monk_cheongang');

-- ── 이벤트 전직 NPC (판타지) ──────────────────────────────
INSERT INTO npc_definitions
    (story_config_id, npc_key, name, npc_type, role,
     personality, speech_style, background, knowledge, secrets, secret_threshold, portrait_key)
VALUES
(1,'ancient_vampire','고대 뱀파이어 루시온','event','event_trigger',
 '수백 년을 살아온 고귀한 존재. 강한 의지를 가진 자에게 흥미를 느낀다.',
 '고풍스럽고 느린 말투. 압도적인 격차감.',
 '천 년 전 저주받아 뱀파이어가 된 기사. 자신의 피를 이어줄 후계자를 찾고 있다.',
 '["뱀파이어 전직 조건","고대 저주의 비밀"]',
 '["사실 이 저주를 풀고 싶어한다"]',
 80, 'npc_ancient_vampire'),
(1,'cursed_paladin','저주받은 성기사 아르카인','event','event_trigger',
 '신의 저주를 받아 어둠으로 타락한 성기사.',
 '끊어지는 듯한 말투. 분노와 슬픔이 섞여 있다.',
 '왕국 최강의 성기사였으나 마물과의 싸움에서 저주를 받았다.',
 '["어둠의 기사 전직 방법","저주의 본질"]',
 '["저주를 풀 방법이 있지만 알려주지 않는다"]',
 65, 'npc_cursed_paladin'),
(1,'mad_arcanist','폭주 마법사 제라드','event','event_trigger',
 '금지된 마법서에 잠식되어 이성의 절반을 잃었다.',
 '갑자기 말투가 바뀐다. 정상적일 때는 학자, 폭주 시엔 광기.',
 '왕국 최고의 마법 연구자였으나 금지된 마법서를 연구하다 잠식됐다.',
 '["금지된 마법서 위치","마법 폭주 전직 조건"]',
 '["금지된 마법서가 살아있는 존재라는 걸 알고 있다"]',
 70, 'npc_mad_arcanist');

-- ── 이벤트 전직 NPC (무협) ────────────────────────────────
INSERT INTO npc_definitions
    (story_config_id, npc_key, name, npc_type, role,
     personality, speech_style, background, knowledge, secrets, secret_threshold, portrait_key)
VALUES
(2,'poison_elder','독문 장로 명사','event','event_trigger',
 '늙고 병들었지만 눈빛은 날카롭다.',
 '느리고 쉰 목소리. 독에 대해 이야기할 때만 생기가 돈다.',
 '독문 마지막 생존자. 죽기 전에 독공을 전수하고 싶어한다.',
 '["독문 비전 독공","모든 독의 해독법"]',
 '["독문 멸문의 진짜 원인을 알고 있다"]',
 60, 'npc_poison_elder'),
(2,'old_ghost','천년 원혼 창혼','event','event_trigger',
 '죽어서도 세상에 남은 천년 원혼. 슬프고 외롭다.',
 '바람 소리 같은 말투. 감정의 기복이 크다.',
 '천 년 전 억울하게 죽은 무림 고수. 한을 풀지 못해 원혼으로 남았다.',
 '["빙의 전직 방법","원혼의 무공"]',
 '["빙의 후 주도권 싸움이 있을 수 있다"]',
 55, 'npc_old_ghost'),
(2,'broken_master','무공 폐인 노인 철심','event','event_trigger',
 '모든 무공을 잃고 거지처럼 떠도는 노인.',
 '힘없고 무기력한 말투. 누군가 진심을 보이면 말이 많아진다.',
 '한때 강호 최강이었으나 배신으로 모든 것을 잃었다.',
 '["역경 전직 방법","무공 폐인에서 각성하는 비결"]',
 '["아직 무공의 씨앗이 남아있다"]',
 50, 'npc_broken_master');

-- ── 이벤트 전직 NPC (동양 판타지) ─────────────────────────
INSERT INTO npc_definitions
    (story_config_id, npc_key, name, npc_type, role,
     personality, speech_style, background, knowledge, secrets, secret_threshold, portrait_key)
VALUES
(3,'dragon_elder','용족 장로 용화','event','event_trigger',
 '인간의 모습을 한 용족. 오만하고 고고하지만 용족의 피를 가진 자에게는 다르다.',
 '간결하고 힘 있는 말투. 용족 언어가 가끔 섞인다.',
 '용족과 인간의 혼혈. 마지막 혈통을 이을 자를 찾아 인간 세상에 내려왔다.',
 '["용족 혈통 각성 방법","용족의 힘"]',
 '["용족이 멸종 위기에 처했다"]',
 75, 'npc_dragon_elder'),
(3,'exiled_immortal','추방된 선인 망선','event','event_trigger',
 '선계에서 쫓겨나 방황하는 선인. 분노와 허무가 뒤섞여 있다.',
 '쓸쓸하고 자조적인 말투.',
 '선계의 규율을 어기고 금지된 술법을 연구하다 추방됐다.',
 '["타락 선인 전직 방법","금지된 선술"]',
 '["금지된 술법이 사실 세계를 구할 수 있다고 믿는다"]',
 65, 'npc_exiled_immortal'),
(3,'phoenix_messenger','봉황의 사자 홍우','event','event_trigger',
 '봉황의 의지를 전달하는 신비로운 존재.',
 '따뜻하고 신성한 말투. 예언하듯 말한다.',
 '봉황의 사자. 특별한 조건 달성 시 출현.',
 '["봉황 전직 조건","봉황의 가호 능력"]',
 '["봉황이 선택받은 자에게 기대하는 것이 있다"]',
 60, 'npc_phoenix_messenger');

-- ============================================================
-- 4. 위치 (맵)
-- ============================================================
CREATE TABLE locations (
    id              SERIAL PRIMARY KEY,
    story_config_id INTEGER REFERENCES story_configs(id),
    location_key    VARCHAR(100) NOT NULL,
    name            VARCHAR(100) NOT NULL,
    description     TEXT,
    location_type   VARCHAR(30),
    north           VARCHAR(100),
    south           VARCHAR(100),
    east            VARCHAR(100),
    west            VARCHAR(100),
    bg_image_key    VARCHAR(100),
    monster_pool    JSONB DEFAULT '[]',
    created_at      TIMESTAMP DEFAULT NOW()
);

-- ── 판타지 위치 ──────────────────────────────────────────────
INSERT INTO locations
    (story_config_id, location_key, name, description, location_type,
     north, south, east, west, bg_image_key, monster_pool)
VALUES
(1,'f_village','왕도 외곽 마을',
 '평화로웠던 작은 마을. 대장장이와 현자가 머무는 곳이다.',
 'town', 'f_forest', NULL, 'f_plains', NULL, 'bg_f_village', '[]'),
(1,'f_forest','어둠의 숲',
 '울창한 나무들이 햇빛을 가린 음산한 숲. 약한 마물들이 출몰한다.',
 'field', 'f_cave', 'f_village', NULL, NULL, 'bg_f_forest', '["f_slime","f_goblin","f_wolf"]'),
(1,'f_plains','초원 지대',
 '끝없이 펼쳐진 푸른 초원. 야생 몬스터가 돌아다닌다.',
 'field', NULL, NULL, 'f_ruins', 'f_village', 'bg_f_plains', '["f_slime","f_boar","f_bandit"]'),
(1,'f_cave','마물의 동굴',
 '숲 깊숙한 곳의 어두운 동굴. 강력한 마물들이 서식한다.',
 'dungeon', NULL, 'f_forest', NULL, NULL, 'bg_f_cave', '["f_skeleton","f_orc","f_troll"]'),
(1,'f_ruins','고대 유적',
 '무너진 왕국의 유적지. 보스 몬스터가 지키고 있다.',
 'boss_room', NULL, NULL, NULL, 'f_plains', 'bg_f_ruins', '["f_golem","f_dark_mage"]');

-- ── 무협 위치 ────────────────────────────────────────────────
INSERT INTO locations
    (story_config_id, location_key, name, description, location_type,
     north, south, east, west, bg_image_key, monster_pool)
VALUES
(2,'m_inn','변방 주막',
 '강호의 소문이 오가는 변방의 작은 주막.',
 'town', 'm_mountain_path', NULL, 'm_bamboo', NULL, 'bg_m_inn', '[]'),
(2,'m_mountain_path','산길',
 '험준한 산을 따라 이어지는 좁은 길. 산적과 야수가 출몰한다.',
 'field', 'm_temple', 'm_inn', NULL, NULL, 'bg_m_mountain_path', '["m_bandit","m_wild_boar","m_snake"]'),
(2,'m_bamboo','대나무 숲',
 '바람에 댓잎이 흔들리는 고요한 숲. 자객들이 숨어 기습하곤 한다.',
 'field', NULL, NULL, 'm_dark_valley', 'm_inn', 'bg_m_bamboo', '["m_bandit","m_assassin_thug","m_wild_boar"]'),
(2,'m_temple','정파 무관',
 '정파 연합의 무술 수련장. 천지 장로가 머무는 곳이다.',
 'town', NULL, 'm_mountain_path', NULL, NULL, 'bg_m_temple', '[]'),
(2,'m_dark_valley','마교 골짜기',
 '검은 기운이 감도는 음침한 골짜기. 마교 수련생들이 경비를 선다.',
 'boss_room', NULL, NULL, NULL, 'm_bamboo', 'bg_m_dark_valley', '["m_dark_disciple","m_dark_warrior"]');

-- ── 동양 판타지 위치 ─────────────────────────────────────────
INSERT INTO locations
    (story_config_id, location_key, name, description, location_type,
     north, south, east, west, bg_image_key, monster_pool)
VALUES
(3,'e_village','산자락 마을',
 '선계와 요계의 경계 근처 작은 마을. 무녀 미호가 머무는 곳이다.',
 'town', 'e_spirit_forest', NULL, 'e_river', NULL, 'bg_e_village', '[]'),
(3,'e_spirit_forest','영혼의 숲',
 '영적 기운이 가득한 신비로운 숲. 하급 요괴들이 돌아다닌다.',
 'field', 'e_shrine', 'e_village', NULL, NULL, 'bg_e_spirit_forest', '["e_fox_spirit","e_tree_demon","e_wisp"]'),
(3,'e_river','황천강 나루터',
 '이승과 저승의 경계에 흐르는 강. 물 요괴가 출몰한다.',
 'field', NULL, NULL, 'e_demon_gate', 'e_village', 'bg_e_river', '["e_water_spirit","e_fox_spirit","e_kappa"]'),
(3,'e_shrine','봉인의 사당',
 '고대 결계가 설치된 신성한 장소. 백운 선인이 머무는 곳이다.',
 'town', NULL, 'e_spirit_forest', NULL, NULL, 'bg_e_shrine', '[]'),
(3,'e_demon_gate','요계의 문',
 '요계로 통하는 차원의 균열. 강력한 요괴들이 쏟아져 나온다.',
 'boss_room', NULL, NULL, NULL, 'e_river', 'bg_e_demon_gate', '["e_oni","e_nine_tail"]');

-- ============================================================
-- 5. 몬스터 정의
-- ============================================================
CREATE TABLE monsters (
    id              SERIAL PRIMARY KEY,
    story_config_id INTEGER REFERENCES story_configs(id),
    monster_key     VARCHAR(100) NOT NULL,
    name            VARCHAR(100) NOT NULL,
    description     TEXT,
    tier            VARCHAR(20) DEFAULT 'common',
    level_range     INT4RANGE,
    hp              INTEGER NOT NULL,
    atk             INTEGER NOT NULL,
    def             INTEGER NOT NULL,
    agi             INTEGER NOT NULL,
    spd             INTEGER NOT NULL,
    exp_reward      INTEGER DEFAULT 0,
    gold_reward     INTEGER DEFAULT 0,
    drop_table      JSONB DEFAULT '[]',
    status_skills   JSONB DEFAULT '[]',
    cc_resistance   REAL DEFAULT 0.0,
    special_attacks JSONB DEFAULT '[]',
    image_key       VARCHAR(100),
    created_at      TIMESTAMP DEFAULT NOW()
);

-- ── 판타지 몬스터 ────────────────────────────────────────────
INSERT INTO monsters
    (story_config_id, monster_key, name, description, tier, level_range,
     hp, atk, def, agi, spd, exp_reward, gold_reward,
     drop_table, status_skills, cc_resistance, special_attacks, image_key)
VALUES
(1,'f_slime','슬라임','초록색 점액질 생명체. 느리지만 끈적끈적하다.','common','[1,5)',
 30,5,2,1,1, 25,8,
 '[{"item_key":"f_hp_potion","chance":0.18}]',
 '[]', 0, '[]', 'monster_f_slime'),
(1,'f_goblin','고블린','작지만 사악한 녹색 괴물. 물건을 훔친다.','common','[1,6)',
 45,8,3,4,4, 40,15,
 '[{"item_key":"f_ring_power","chance":0.02},{"item_key":"f_hp_potion","chance":0.15}]',
 '[]', 0, '[]', 'monster_f_goblin'),
(1,'f_wolf','숲 늑대','이빨을 드러내는 야생 늑대. 출혈을 유발한다.','common','[2,7)',
 50,10,4,6,7, 50,10,
 '[{"item_key":"f_leather_armor","chance":0.04},{"item_key":"f_hp_potion","chance":0.15}]',
 '[{"status":"bleeding","chance":0.25,"duration":2}]', 0, '[]', 'monster_f_wolf'),
(1,'f_boar','야생 멧돼지','거대한 엄니의 난폭한 멧돼지. 돌진 시 기절.','common','[2,7)',
 65,12,6,3,4, 55,15,
 '[{"item_key":"f_hp_potion","chance":0.18}]',
 '[{"status":"stun","chance":0.12,"duration":1}]', 0, '[]', 'monster_f_boar'),
(1,'f_bandit','초원 산적','여행자를 습격하는 산적. 골드를 많이 지닌다.','common','[3,8)',
 55,11,5,5,5, 50,30,
 '[{"item_key":"f_iron_sword","chance":0.05},{"item_key":"f_hp_potion","chance":0.2}]',
 '[]', 0, '[]', 'monster_f_bandit'),
(1,'f_skeleton','해골 전사','어둠의 마법으로 되살아난 전사의 유골.','elite','[4,10)',
 90,15,8,4,3, 100,35,
 '[{"item_key":"f_shadow_cloak","chance":0.015},{"item_key":"f_iron_sword","chance":0.06},{"item_key":"f_hp_potion","chance":0.2}]',
 '[]', 0.2, '[]', 'monster_f_skeleton'),
(1,'f_orc','오크 전사','거대한 체구의 흉폭한 오크. 기절시킬 수 있다.','elite','[5,12)',
 120,18,10,3,3, 140,45,
 '[{"item_key":"f_chain_mail","chance":0.06},{"item_key":"f_ring_power","chance":0.04},{"item_key":"f_hp_potion","chance":0.22}]',
 '[{"status":"stun","chance":0.18,"duration":1}]', 0.2, '[]', 'monster_f_orc'),
(1,'f_troll','동굴 트롤','재생 능력을 가진 거대 괴물.','rare','[7,15)',
 180,22,12,2,2, 200,65,
 '[{"item_key":"f_holy_sword","chance":0.012},{"item_key":"f_flame_blade","chance":0.03},{"item_key":"f_chain_mail","chance":0.06}]',
 '[]', 0.35, '[]', 'monster_f_troll'),
(1,'f_golem','고대 골렘','유적을 지키는 거대 석상. 방어력이 극도로 높다.','rare','[8,16)',
 220,20,18,1,1, 280,80,
 '[{"item_key":"f_guardian_plate","chance":0.015},{"item_key":"f_chain_mail","chance":0.08},{"item_key":"f_amulet_guard","chance":0.05}]',
 '[{"status":"stun","chance":0.25,"duration":1}]',
 0.4, '[{"name":"대지 강타","type":"instant","multiplier":1.5,"status":"stun","status_chance":0.4,"status_duration":1,"trigger_chance":0.2}]',
 'monster_f_golem'),
(1,'f_dark_mage','암흑 마법사','유적 최심부의 마법사. 화염과 독을 동시에 구사한다.','boss','[10,20)',
 300,28,10,8,6, 450,150,
 '[{"item_key":"f_holy_sword","chance":0.025},{"item_key":"f_guardian_plate","chance":0.02},{"item_key":"f_flame_blade","chance":0.08},{"item_key":"f_magic_staff","chance":0.12},{"item_key":"f_shadow_cloak","chance":0.04}]',
 '[{"status":"burn","chance":0.3,"duration":3},{"status":"poison","chance":0.2,"duration":3}]',
 0.6, '[{"name":"멸화의 마법진","type":"charge","charge_turns":1,"multiplier":2.5,"status":"burn","status_chance":0.7,"status_duration":3,"trigger_chance":0.25},{"name":"암흑 연쇄","type":"instant","multiplier":1.4,"status":"poison","status_chance":0.5,"status_duration":3,"trigger_chance":0.2}]',
 'monster_f_dark_mage');

-- ── 무협 몬스터 ──────────────────────────────────────────────
INSERT INTO monsters
    (story_config_id, monster_key, name, description, tier, level_range,
     hp, atk, def, agi, spd, exp_reward, gold_reward,
     drop_table, status_skills, cc_resistance, special_attacks, image_key)
VALUES
(2,'m_bandit','산길 산적','산길을 떠도는 하급 산적.','common','[1,5)',
 40,7,3,3,3, 25,12,
 '[{"item_key":"m_healing_pill","chance":0.18}]',
 '[]', 0, '[]', 'monster_m_bandit'),
(2,'m_wild_boar','산 멧돼지','산의 거대한 멧돼지. 돌진 시 기절.','common','[1,6)',
 55,10,5,2,4, 40,8,
 '[{"item_key":"m_healing_pill","chance":0.15}]',
 '[{"status":"stun","chance":0.1,"duration":1}]', 0, '[]', 'monster_m_wild_boar'),
(2,'m_snake','맹독 사','풀숲의 맹독 뱀. 독이 매우 강하다.','common','[2,7)',
 35,8,2,7,8, 35,8,
 '[{"item_key":"m_antidote_herb","chance":0.2},{"item_key":"m_healing_pill","chance":0.12}]',
 '[{"status":"poison","chance":0.35,"duration":3}]', 0, '[]', 'monster_m_snake'),
(2,'m_assassin_thug','암살 졸개','대나무 숲의 마교 하수인. 빠르고 은밀하다.','elite','[4,10)',
 70,14,5,8,7, 100,28,
 '[{"item_key":"m_shadow_blade","chance":0.02},{"item_key":"m_steel_jian","chance":0.06},{"item_key":"m_healing_pill","chance":0.2}]',
 '[{"status":"bleeding","chance":0.28,"duration":2}]', 0.2, '[]', 'monster_m_assassin_thug'),
(2,'m_dark_disciple','마교 수련생','마교의 기본 무공을 익힌 수련생.','elite','[5,12)',
 100,16,8,5,5, 130,40,
 '[{"item_key":"m_blood_armor","chance":0.012},{"item_key":"m_iron_vest","chance":0.06},{"item_key":"m_qi_ring","chance":0.04}]',
 '[{"status":"bleeding","chance":0.15,"duration":2}]', 0.2, '[]', 'monster_m_dark_disciple'),
(2,'m_dark_warrior','마교 무사','마교의 실전 무사. 혈마공을 구사한다.','boss','[8,18)',
 250,25,12,7,6, 400,120,
 '[{"item_key":"m_heaven_blade","chance":0.02},{"item_key":"m_blood_armor","chance":0.025},{"item_key":"m_shadow_blade","chance":0.07},{"item_key":"m_iron_vest","chance":0.1}]',
 '[{"status":"bleeding","chance":0.3,"duration":3},{"status":"stun","chance":0.15,"duration":1}]',
 0.55, '[{"name":"혈마대법","type":"charge","charge_turns":1,"multiplier":2.5,"status":"bleeding","status_chance":0.8,"status_duration":3,"trigger_chance":0.2},{"name":"혈살장","type":"instant","multiplier":1.5,"status":"stun","status_chance":0.35,"status_duration":1,"trigger_chance":0.2}]',
 'monster_m_dark_warrior');

-- ── 동양 판타지 몬스터 ───────────────────────────────────────
INSERT INTO monsters
    (story_config_id, monster_key, name, description, tier, level_range,
     hp, atk, def, agi, spd, exp_reward, gold_reward,
     drop_table, status_skills, cc_resistance, special_attacks, image_key)
VALUES
(3,'e_fox_spirit','여우 요령','영혼의 숲의 하급 여우 요괴. 환술로 혼란을 준다.','common','[1,5)',
 35,6,2,6,6, 25,7,
 '[{"item_key":"e_fox_bead","chance":0.02},{"item_key":"e_spirit_herb","chance":0.15}]',
 '[]', 0, '[]', 'monster_e_fox_spirit'),
(3,'e_tree_demon','나무 요괴','고목에 깃든 원한이 형체를 가진 요괴. 독을 뿜는다.','common','[1,6)',
 60,9,7,1,1, 40,10,
 '[{"item_key":"e_spirit_herb","chance":0.18}]',
 '[{"status":"poison","chance":0.22,"duration":2}]', 0, '[]', 'monster_e_tree_demon'),
(3,'e_wisp','도깨비불','밤에 나타나는 불꽃 정령. 닿으면 화상.','common','[2,7)',
 30,11,1,8,8, 35,8,
 '[{"item_key":"e_purify_charm","chance":0.15},{"item_key":"e_spirit_herb","chance":0.12}]',
 '[{"status":"burn","chance":0.3,"duration":2}]', 0, '[]', 'monster_e_wisp'),
(3,'e_water_spirit','물 귀신','황천강의 원혼. 물속으로 끌어당긴다.','common','[2,7)',
 50,10,4,5,5, 50,12,
 '[{"item_key":"e_jade_sword","chance":0.03},{"item_key":"e_spirit_herb","chance":0.15}]',
 '[{"status":"freeze","chance":0.22,"duration":1}]', 0, '[]', 'monster_e_water_spirit'),
(3,'e_kappa','갓파','물가의 요괴. 빙결에 특화.','elite','[4,10)',
 80,14,6,6,5, 100,25,
 '[{"item_key":"e_spirit_robe","chance":0.04},{"item_key":"e_jade_sword","chance":0.05},{"item_key":"e_spirit_herb","chance":0.2}]',
 '[{"status":"freeze","chance":0.28,"duration":1}]', 0.2, '[]', 'monster_e_kappa'),
(3,'e_oni','오니','붉은 피부에 뿔 달린 상급 요괴. 압도적인 물리력.','rare','[7,15)',
 180,22,14,4,4, 220,70,
 '[{"item_key":"e_celestial_crown","chance":0.012},{"item_key":"e_thunder_staff","chance":0.03},{"item_key":"e_spirit_robe","chance":0.06}]',
 '[{"status":"stun","chance":0.22,"duration":1}]', 0.35, '[]', 'monster_e_oni'),
(3,'e_nine_tail','구미호','아홉 꼬리의 요계 강자. 환술과 호화로 공격한다.','boss','[10,20)',
 280,26,11,10,9, 420,110,
 '[{"item_key":"e_celestial_crown","chance":0.025},{"item_key":"e_fox_bead","chance":0.08},{"item_key":"e_thunder_staff","chance":0.07},{"item_key":"e_spirit_robe","chance":0.1}]',
 '[{"status":"burn","chance":0.28,"duration":3},{"status":"stun","chance":0.2,"duration":1}]',
 0.6, '[{"name":"구미 호화","type":"charge","charge_turns":1,"multiplier":2.8,"status":"burn","status_chance":0.75,"status_duration":3,"trigger_chance":0.25},{"name":"환혹의 눈빛","type":"instant","multiplier":1.0,"status":"sleep","status_chance":0.4,"status_duration":2,"trigger_chance":0.15}]',
 'monster_e_nine_tail');

-- ============================================================
-- 6. 아이템 정의
-- ============================================================
CREATE TABLE item_definitions (
    id              SERIAL PRIMARY KEY,
    story_config_id INTEGER REFERENCES story_configs(id),
    item_key        VARCHAR(100) NOT NULL,
    name            VARCHAR(100) NOT NULL,
    description     TEXT,
    item_type       VARCHAR(30) NOT NULL,
    slot            VARCHAR(30),
    rarity          VARCHAR(20) DEFAULT 'common',
    atk_bonus       INTEGER DEFAULT 0,
    def_bonus       INTEGER DEFAULT 0,
    agi_bonus       INTEGER DEFAULT 0,
    spd_bonus       INTEGER DEFAULT 0,
    hp_bonus        INTEGER DEFAULT 0,
    mp_bonus        INTEGER DEFAULT 0,
    heal_amount     INTEGER DEFAULT 0,
    effect          JSONB DEFAULT '{}',
    buy_price       INTEGER DEFAULT 0,
    sell_price      INTEGER DEFAULT 0,
    image_key       VARCHAR(100),
    created_at      TIMESTAMP DEFAULT NOW()
);

-- ── 판타지 아이템 ────────────────────────────────────────────
INSERT INTO item_definitions
    (story_config_id, item_key, name, description, item_type, slot, rarity,
     atk_bonus, def_bonus, agi_bonus, spd_bonus, hp_bonus, mp_bonus,
     heal_amount, effect, buy_price, sell_price, image_key)
VALUES
(1,'f_hp_potion','치유 포션','HP를 30 회복.','consumable',NULL,'common',
 0,0,0,0,0,0, 30,'{}', 20,8, 'item_f_hp_potion'),
(1,'f_mp_potion','마나 포션','MP를 20 회복.','consumable',NULL,'common',
 0,0,0,0,0,0, 0,'{"mp_restore":20}', 25,10, 'item_f_mp_potion'),
(1,'f_antidote','해독제','독을 해제.','consumable',NULL,'common',
 0,0,0,0,0,0, 0,'{"cure":"poison"}', 15,6, 'item_f_antidote'),
(1,'f_elixir','만능 영약','HP 80 회복.','consumable',NULL,'rare',
 0,0,0,0,0,0, 80,'{}', 150,60, 'item_f_elixir'),
(1,'f_iron_sword','강철 검','잘 단조된 강철 검.','weapon','weapon','uncommon',
 6,0,0,0,0,0, 0,'{}', 80,32, 'item_f_iron_sword'),
(1,'f_magic_staff','마법 지팡이','마력이 깃든 지팡이.','weapon','weapon','uncommon',
 4,0,2,0,0,15, 0,'{}', 90,36, 'item_f_magic_staff'),
(1,'f_flame_blade','화염의 검','공격 시 20% 확률 화상.','weapon','weapon','rare',
 12,0,2,2,0,0, 0,'{"on_hit":{"status":"burn","chance":0.2,"duration":2}}', 250,100, 'item_f_flame_blade'),
(1,'f_holy_sword','성검 엑스칼리스','공격 시 25% 확률 기절.','weapon','weapon','epic',
 18,2,3,3,10,10, 0,'{"on_hit":{"status":"stun","chance":0.25,"duration":1}}', 0,500, 'item_f_holy_sword'),
(1,'f_leather_armor','가죽 갑옷','가볍고 튼튼한 가죽 갑옷.','armor','chest','common',
 0,4,1,0,5,0, 0,'{}', 50,20, 'item_f_leather_armor'),
(1,'f_chain_mail','쇠사슬 갑옷','촘촘한 사슬로 엮은 갑옷.','armor','chest','uncommon',
 0,6,0,-1,10,0, 0,'{}', 70,28, 'item_f_chain_mail'),
(1,'f_guardian_plate','수호자의 성갑','전설 갑옷. 모든 스탯 상승.','armor','chest','epic',
 2,14,2,0,30,10, 0,'{}', 0,450, 'item_f_guardian_plate'),
(1,'f_ring_power','힘의 반지','공격력을 높여주는 반지.','accessory','ring','uncommon',
 3,0,0,0,0,0, 0,'{}', 60,24, 'item_f_ring_power'),
(1,'f_amulet_guard','수호의 부적','방어력을 높여주는 부적.','accessory','necklace','uncommon',
 0,3,0,0,5,0, 0,'{}', 65,26, 'item_f_amulet_guard'),
(1,'f_shadow_cloak','그림자 망토','전설의 망토. 회피율 극대화.','accessory','necklace','epic',
 0,2,8,6,0,0, 0,'{}', 0,400, 'item_f_shadow_cloak');

-- ── 무협 아이템 ──────────────────────────────────────────────
INSERT INTO item_definitions
    (story_config_id, item_key, name, description, item_type, slot, rarity,
     atk_bonus, def_bonus, agi_bonus, spd_bonus, hp_bonus, mp_bonus,
     heal_amount, effect, buy_price, sell_price, image_key)
VALUES
(2,'m_healing_pill','금창약','HP를 30 회복.','consumable',NULL,'common',
 0,0,0,0,0,0, 30,'{}', 20,8, 'item_m_healing_pill'),
(2,'m_qi_pill','회기단','MP를 20 회복.','consumable',NULL,'common',
 0,0,0,0,0,0, 0,'{"mp_restore":20}', 25,10, 'item_m_qi_pill'),
(2,'m_antidote_herb','해독초','독을 중화.','consumable',NULL,'common',
 0,0,0,0,0,0, 0,'{"cure":"poison"}', 15,6, 'item_m_antidote_herb'),
(2,'m_divine_pill','천원단','HP 80 회복.','consumable',NULL,'rare',
 0,0,0,0,0,0, 80,'{}', 150,60, 'item_m_divine_pill'),
(2,'m_steel_jian','강철 검','무림의 튼튼한 검.','weapon','weapon','uncommon',
 6,0,1,0,0,0, 0,'{}', 80,32, 'item_m_steel_jian'),
(2,'m_shadow_blade','암영도','공격 시 20% 확률 출혈.','weapon','weapon','rare',
 10,0,4,2,0,0, 0,'{"on_hit":{"status":"bleeding","chance":0.2,"duration":3}}', 200,80, 'item_m_shadow_blade'),
(2,'m_heaven_blade','천마검','공격 시 15% 확률 기절.','weapon','weapon','epic',
 16,0,5,5,0,15, 0,'{"on_hit":{"status":"stun","chance":0.15,"duration":1}}', 0,480, 'item_m_heaven_blade'),
(2,'m_iron_vest','철갑의','무림인의 가벼운 철 갑옷.','armor','chest','uncommon',
 0,6,0,0,10,0, 0,'{}', 70,28, 'item_m_iron_vest'),
(2,'m_blood_armor','혈갑','마교 혈공으로 단련된 전설 갑옷.','armor','chest','epic',
 3,12,2,0,25,10, 0,'{}', 0,420, 'item_m_blood_armor'),
(2,'m_qi_ring','기공 반지','내공 순환을 돕는 반지.','accessory','ring','uncommon',
 2,0,0,1,0,10, 0,'{}', 60,24, 'item_m_qi_ring');

-- ── 동양 판타지 아이템 ───────────────────────────────────────
INSERT INTO item_definitions
    (story_config_id, item_key, name, description, item_type, slot, rarity,
     atk_bonus, def_bonus, agi_bonus, spd_bonus, hp_bonus, mp_bonus,
     heal_amount, effect, buy_price, sell_price, image_key)
VALUES
(3,'e_spirit_herb','영초','HP를 30 회복.','consumable',NULL,'common',
 0,0,0,0,0,0, 30,'{}', 20,8, 'item_e_spirit_herb'),
(3,'e_mana_dew','선이슬','MP를 20 회복.','consumable',NULL,'common',
 0,0,0,0,0,0, 0,'{"mp_restore":20}', 25,10, 'item_e_mana_dew'),
(3,'e_purify_charm','정화 부적','독과 저주를 해제.','consumable',NULL,'common',
 0,0,0,0,0,0, 0,'{"cure":"poison"}', 15,6, 'item_e_purify_charm'),
(3,'e_immortal_peach','선도','HP 80 회복.','consumable',NULL,'rare',
 0,0,0,0,0,0, 80,'{}', 150,60, 'item_e_immortal_peach'),
(3,'e_jade_sword','옥검','법력이 깃든 옥 검.','weapon','weapon','uncommon',
 5,0,2,1,0,10, 0,'{}', 85,34, 'item_e_jade_sword'),
(3,'e_thunder_staff','뇌신 법장','공격 시 15% 확률 기절.','weapon','weapon','rare',
 11,0,1,2,0,15, 0,'{"on_hit":{"status":"stun","chance":0.15,"duration":1}}', 220,88, 'item_e_thunder_staff'),
(3,'e_celestial_crown','천관','공격 시 20% 확률 빙결.','accessory','necklace','epic',
 5,5,5,5,15,25, 0,'{"on_hit":{"status":"freeze","chance":0.2,"duration":1}}', 0,520, 'item_e_celestial_crown'),
(3,'e_spirit_robe','영혼 도포','영적 보호막이 깃든 도포.','armor','chest','uncommon',
 0,5,1,0,5,10, 0,'{}', 75,30, 'item_e_spirit_robe'),
(3,'e_fox_bead','여우 구슬','요력이 담긴 구슬. 민첩 상승.','accessory','necklace','uncommon',
 0,0,3,2,0,5, 0,'{}', 70,28, 'item_e_fox_bead');

-- ============================================================
-- 7. 이미지 에셋
-- ============================================================
CREATE TABLE game_assets (
    id              SERIAL PRIMARY KEY,
    asset_key       VARCHAR(100) UNIQUE NOT NULL,
    asset_type      VARCHAR(30),
    story_config_id INTEGER REFERENCES story_configs(id),
    file_path       VARCHAR(500),
    prompt_used     TEXT,
    is_generated    BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- 8. 플레이어
-- ============================================================
CREATE TABLE players (
    id              SERIAL PRIMARY KEY,
    story_config_id INTEGER REFERENCES story_configs(id),
    name            VARCHAR(100) NOT NULL,
    job_key         VARCHAR(50),
    job_tier        INTEGER DEFAULT 1,
    job_name        VARCHAR(100),
    level           INTEGER DEFAULT 1,
    exp             INTEGER DEFAULT 0,
    exp_next        INTEGER DEFAULT 100,
    gold            INTEGER DEFAULT 10,
    hp              INTEGER DEFAULT 100,
    hp_max          INTEGER DEFAULT 100,
    mp              INTEGER DEFAULT 50,
    mp_max          INTEGER DEFAULT 50,
    atk             INTEGER DEFAULT 10,
    def             INTEGER DEFAULT 5,
    agi             INTEGER DEFAULT 5,
    spd             INTEGER DEFAULT 5,
    stat_points     INTEGER DEFAULT 0,
    difficulty      REAL DEFAULT 1.0,
    status_effects  JSONB DEFAULT '{}',
    current_location VARCHAR(100),
    active_battle_id INTEGER,
    is_dead         BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMP DEFAULT NOW(),
    updated_at      TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- 9. 인벤토리
-- ============================================================
CREATE TABLE inventory (
    id              SERIAL PRIMARY KEY,
    player_id       INTEGER REFERENCES players(id) ON DELETE CASCADE,
    item_key        VARCHAR(100) NOT NULL,
    item_name       VARCHAR(100) NOT NULL,
    item_type       VARCHAR(30) NOT NULL,
    slot            VARCHAR(30),
    quantity        INTEGER DEFAULT 1,
    is_equipped     BOOLEAN DEFAULT FALSE,
    equip_index     INTEGER DEFAULT 0,
    atk_bonus       INTEGER DEFAULT 0,
    def_bonus       INTEGER DEFAULT 0,
    agi_bonus       INTEGER DEFAULT 0,
    spd_bonus       INTEGER DEFAULT 0,
    hp_bonus        INTEGER DEFAULT 0,
    mp_bonus        INTEGER DEFAULT 0,
    heal_amount     INTEGER DEFAULT 0,
    effect          JSONB DEFAULT '{}',
    acquired_at     TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- 10. 전투
-- ============================================================
CREATE TABLE battles (
    id              SERIAL PRIMARY KEY,
    player_id       INTEGER REFERENCES players(id) ON DELETE CASCADE,
    monster_key     VARCHAR(100) NOT NULL,
    monster_name    VARCHAR(100) NOT NULL,
    monster_hp      INTEGER NOT NULL,
    monster_hp_max  INTEGER NOT NULL,
    monster_atk     INTEGER NOT NULL,
    monster_def     INTEGER NOT NULL,
    monster_agi     INTEGER NOT NULL,
    monster_spd     INTEGER NOT NULL,
    monster_status  JSONB DEFAULT '{}',
    is_active       BOOLEAN DEFAULT TRUE,
    result          VARCHAR(20),
    total_dmg_dealt INTEGER DEFAULT 0,
    total_dmg_taken INTEGER DEFAULT 0,
    turns           INTEGER DEFAULT 0,
    exp_gained          INTEGER DEFAULT 0,
    gold_gained         INTEGER DEFAULT 0,
    item_dropped        VARCHAR(100),
    player_hp_at_start  INTEGER,
    player_mp_at_start  INTEGER,
    started_at          TIMESTAMP DEFAULT NOW(),
    ended_at            TIMESTAMP
);

-- ============================================================
-- 11. 전투 로그
-- ============================================================
CREATE TABLE battle_logs (
    id              SERIAL PRIMARY KEY,
    battle_id       INTEGER REFERENCES battles(id) ON DELETE CASCADE,
    player_id       INTEGER REFERENCES players(id) ON DELETE CASCADE,
    turn_number     INTEGER NOT NULL,
    action          VARCHAR(30),
    player_dmg      INTEGER DEFAULT 0,
    is_crit         BOOLEAN DEFAULT FALSE,
    is_dodge        BOOLEAN DEFAULT FALSE,
    monster_dmg     INTEGER DEFAULT 0,
    status_dmg      INTEGER DEFAULT 0,
    player_hp_after   INTEGER,
    monster_hp_after  INTEGER,
    created_at      TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- 12. NPC 관계도
-- ============================================================
CREATE TABLE npc_relationships (
    id              SERIAL PRIMARY KEY,
    player_id       INTEGER REFERENCES players(id) ON DELETE CASCADE,
    npc_key         VARCHAR(50) NOT NULL,
    score           INTEGER DEFAULT 0,
    interaction_count INTEGER DEFAULT 0,
    last_talked_at  TIMESTAMP,
    UNIQUE(player_id, npc_key)
);

-- ============================================================
-- 13. 대화 히스토리
-- ============================================================
CREATE TABLE game_messages (
    id              SERIAL PRIMARY KEY,
    player_id       INTEGER REFERENCES players(id) ON DELETE CASCADE,
    role            VARCHAR(20) NOT NULL,
    content         TEXT NOT NULL,
    npc_key         VARCHAR(50),
    created_at      TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- 14. 기억 (pgvector RAG)
-- ============================================================
CREATE TABLE memories (
    id              SERIAL PRIMARY KEY,
    player_id       INTEGER REFERENCES players(id) ON DELETE CASCADE,
    content         TEXT NOT NULL,
    embedding       vector(384),
    memory_type     VARCHAR(30) DEFAULT 'event',
    created_at      TIMESTAMP DEFAULT NOW()
);

CREATE INDEX memories_embedding_idx
    ON memories USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

-- ============================================================
-- 15. 퀘스트
-- ============================================================
CREATE TABLE quests (
    id              SERIAL PRIMARY KEY,
    player_id       INTEGER REFERENCES players(id) ON DELETE CASCADE,
    story_config_id INTEGER REFERENCES story_configs(id),
    title           VARCHAR(200) NOT NULL,
    description     TEXT,
    quest_type      VARCHAR(30) DEFAULT 'main',
    status          VARCHAR(20) DEFAULT 'active',
    objectives      JSONB DEFAULT '[]',
    exp_reward      INTEGER DEFAULT 0,
    gold_reward     INTEGER DEFAULT 0,
    item_reward     VARCHAR(100),
    given_by_npc    VARCHAR(50),
    created_at      TIMESTAMP DEFAULT NOW(),
    completed_at    TIMESTAMP
);

-- ============================================================
-- 16. 스킬 정의
-- ============================================================
CREATE TABLE skill_definitions (
    id              SERIAL PRIMARY KEY,
    skill_key       VARCHAR(50) UNIQUE NOT NULL,
    name            VARCHAR(100) NOT NULL,
    description     TEXT,
    skill_type      VARCHAR(10) NOT NULL,       -- 'passive' | 'active'
    job_key         VARCHAR(50),                -- NULL = 공용
    unlock_level    INTEGER DEFAULT 1,          -- 해금 최소 레벨
    unlock_tier     INTEGER DEFAULT 1,          -- 해금 최소 직업 단계
    max_level       INTEGER DEFAULT 3,          -- 최대 강화 레벨
    mp_cost         INTEGER DEFAULT 0,          -- 액티브 MP 소모
    -- 패시브 효과 (per skill_level 배율, 예: 0.07 = 7%)
    atk_pct         FLOAT DEFAULT 0,
    def_pct         FLOAT DEFAULT 0,
    agi_pct         FLOAT DEFAULT 0,
    spd_pct         FLOAT DEFAULT 0,
    hp_pct          FLOAT DEFAULT 0,
    mp_pct          FLOAT DEFAULT 0,
    -- 액티브 효과
    effect_type     VARCHAR(30) DEFAULT 'damage_bonus', -- 'damage_bonus' | 'heal' | 'buff'
    effect_value    FLOAT DEFAULT 1.5,          -- level 1 기준 데미지 배율 (또는 회복량 비율)
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ── 판타지 스킬 ──────────────────────────────────────────────
INSERT INTO skill_definitions
    (skill_key, name, description, skill_type, job_key, unlock_level, unlock_tier, mp_cost,
     atk_pct, def_pct, agi_pct, spd_pct, hp_pct, mp_pct, effect_type, effect_value)
VALUES
-- warrior
('warrior_body',  '단단한 몸',      '검과 방패로 단련된 강인한 육체. 방어력이 오른다.','passive','warrior',1,1,0, 0,0.06,0,0,0,0,'damage_bonus',0),
('warrior_power', '강인한 힘',      '피와 땀으로 쌓은 진정한 전사의 힘.','passive','warrior',5,1,0, 0.07,0,0,0,0,0,'damage_bonus',0),
('warrior_rage',  '전사의 분노',    '분노를 폭발시켜 강력한 일격을 가한다. MP 소모.','active','warrior',1,2,20, 0,0,0,0,0,0,'damage_bonus',1.5),
-- mage
('mage_focus',   '마력집중',       '호흡을 고르며 마력을 극대화한다.','passive','mage',1,1,0, 0,0,0,0,0,0.09,'damage_bonus',0),
('mage_eye',     '매의 눈',        '예리한 관찰로 적의 빈틈을 노린다.','passive','mage',5,1,0, 0,0,0.06,0,0,0,'damage_bonus',0),
('mage_burst',   '마력 폭발',      '내부에 응축된 마력을 한 번에 폭발시킨다.','active','mage',1,2,25, 0,0,0,0,0,0,'damage_bonus',1.6),
-- rogue
('rogue_step',   '그림자 발걸음',  '소리 없이 움직이는 발걸음. 회피가 높아진다.','passive','rogue',1,1,0, 0,0,0.08,0,0,0,'damage_bonus',0),
('rogue_sense',  '날카로운 감각',  '전투 감각이 예리해져 속도가 빨라진다.','passive','rogue',5,1,0, 0,0,0,0.06,0,0,'damage_bonus',0),
('rogue_strike', '급소 찌르기',    '빈틈을 파고드는 치명적인 일격.','active','rogue',1,2,15, 0,0,0,0,0,0,'damage_bonus',1.4),
-- priest
('priest_grace', '신의 가호',      '신의 축복으로 최대 HP가 증가한다.','passive','priest',1,1,0, 0,0,0,0,0.09,0,'damage_bonus',0),
('priest_mp',    '마력지체',       '성스러운 기운으로 마력이 충만해진다.','passive','priest',5,1,0, 0,0,0,0,0,0.09,'damage_bonus',0),
('priest_heal',  '신성한 빛',      '성스러운 빛으로 상처를 치유한다.','active','priest',1,2,22, 0,0,0,0,0,0,'heal',0.3),
-- knight
('knight_wall',  '철벽',           '철갑처럼 단단한 방어 태세.','passive','knight',1,1,0, 0,0.09,0,0,0,0,'damage_bonus',0),
('knight_life',  '수호자의 생명',  '강인한 의지로 최대 HP가 상승한다.','passive','knight',5,1,0, 0,0,0,0,0.11,0,'damage_bonus',0),
('knight_shield','성스러운 방패',  '빛의 방패로 다가오는 피해를 막아낸다.','active','knight',1,2,15, 0,0,0,0,0,0,'buff',0.3),
-- archer
('archer_eye',   '매의 눈',        '조준 실력이 향상되어 민첩성이 오른다.','passive','archer',1,1,0, 0,0,0.07,0,0,0,'damage_bonus',0),
('archer_foot',  '빠른 발',        '전장을 가볍게 누비는 발놀림.','passive','archer',5,1,0, 0,0,0,0.08,0,0,'damage_bonus',0),
('archer_shot',  '집중 사격',      '온 신경을 집중하여 급소를 노린다.','active','archer',1,2,18, 0,0,0,0,0,0,'damage_bonus',1.4);

-- ── 무협 스킬 ────────────────────────────────────────────────
INSERT INTO skill_definitions
    (skill_key, name, description, skill_type, job_key, unlock_level, unlock_tier, mp_cost,
     atk_pct, def_pct, agi_pct, spd_pct, hp_pct, mp_pct, effect_type, effect_value)
VALUES
-- swordsman
('sword_blade',  '패도의 기운',    '강렬한 검기가 몸을 감싸 공격력이 높아진다.','passive','swordsman',1,1,0, 0.07,0,0,0,0,0,'damage_bonus',0),
('sword_body',   '철근지체',       '극한의 수련으로 단련한 강인한 몸.','passive','swordsman',5,1,0, 0,0.06,0,0,0,0,'damage_bonus',0),
('sword_burst',  '패왕검기',       '패왕의 검기를 폭발적으로 해방한다.','active','swordsman',1,2,20, 0,0,0,0,0,0,'damage_bonus',1.6),
-- monk
('monk_body',    '금강불괴',       '금강의 몸으로 어떤 공격도 버텨낸다.','passive','monk',1,1,0, 0,0.09,0,0,0,0,'damage_bonus',0),
('monk_hp',      '강철신체',       '내공 수련으로 몸이 강철처럼 단단해진다.','passive','monk',5,1,0, 0,0,0,0,0.11,0,'damage_bonus',0),
('monk_palm',    '금강장',         '응축된 내공을 장법으로 폭발시킨다.','active','monk',1,2,18, 0,0,0,0,0,0,'damage_bonus',1.4),
-- assassin
('assassin_step','신법',           '귀신같은 보법으로 적의 눈을 피한다.','passive','assassin',1,1,0, 0,0,0.09,0,0,0,'damage_bonus',0),
('assassin_sense','암기술',        '암기를 다루는 솜씨로 속도가 오른다.','passive','assassin',5,1,0, 0,0,0,0.06,0,0,'damage_bonus',0),
('assassin_kill','필살',           '단 한 번의 일격으로 결판 낸다.','active','assassin',1,2,15, 0,0,0,0,0,0,'damage_bonus',1.5),
-- shaman_w
('shaman_mp',    '신기강화',       '신력을 극대화하여 내공이 충만해진다.','passive','shaman_w',1,1,0, 0,0,0,0,0,0.09,'damage_bonus',0),
('shaman_eye',   '무속의 눈',      '무속의 힘으로 적의 움직임이 보인다.','passive','shaman_w',5,1,0, 0,0,0.06,0,0,0,'damage_bonus',0),
('shaman_curse', '저주의 강림',    '천지신명의 저주가 적에게 내린다.','active','shaman_w',1,2,22, 0,0,0,0,0,0,'damage_bonus',1.4),
-- scholar
('scholar_mp',   '진법의 이해',    '진법의 원리를 꿰뚫어 내공이 깊어진다.','passive','scholar',1,1,0, 0,0,0,0,0,0.08,'damage_bonus',0),
('scholar_eye',  '천리안',         '천리를 꿰뚫는 눈으로 반응이 빨라진다.','passive','scholar',5,1,0, 0,0,0.06,0,0,0,'damage_bonus',0),
('scholar_trap', '천라지망',       '완벽한 진법으로 적의 퇴로를 막는다.','active','scholar',1,2,20, 0,0,0,0,0,0,'damage_bonus',1.4),
-- wanderer
('wanderer_atk', '강호경험',       '강호를 떠돌며 쌓은 실전 경험.','passive','wanderer',1,1,0, 0.06,0,0,0,0,0,'damage_bonus',0),
('wanderer_spd', '바람의 발',      '바람처럼 자유롭게 전장을 누빈다.','passive','wanderer',5,1,0, 0,0,0,0.07,0,0,'damage_bonus',0),
('wanderer_sword','무쌍검무',      '막힘 없는 검무로 연속 공격을 퍼붓는다.','active','wanderer',1,2,18, 0,0,0,0,0,0,'damage_bonus',1.5);

-- ── 동양 판타지 스킬 ─────────────────────────────────────────
INSERT INTO skill_definitions
    (skill_key, name, description, skill_type, job_key, unlock_level, unlock_tier, mp_cost,
     atk_pct, def_pct, agi_pct, spd_pct, hp_pct, mp_pct, effect_type, effect_value)
VALUES
-- exorcist
('exorcist_def', '결계지식',       '결계를 이해하여 몸을 보호하는 법을 익힌다.','passive','exorcist',1,1,0, 0,0.07,0,0,0,0,'damage_bonus',0),
('exorcist_mp',  '선기집중',       '선기를 모아 법력이 강화된다.','passive','exorcist',5,1,0, 0,0,0,0,0,0.08,'damage_bonus',0),
('exorcist_burst','부적 폭발',     '강력한 부적의 기운을 한 번에 폭발시킨다.','active','exorcist',1,2,22, 0,0,0,0,0,0,'damage_bonus',1.5),
-- beast_tamer
('beast_sense',  '수인의 감각',    '야수와 교감하며 오감이 예민해진다.','passive','beast_tamer',1,1,0, 0,0,0.07,0,0,0,'damage_bonus',0),
('beast_power',  '야성의 힘',      '야수의 기운을 받아 공격력이 높아진다.','passive','beast_tamer',5,1,0, 0.06,0,0,0,0,0,'damage_bonus',0),
('beast_unleash','야수 해방',      '봉인을 풀고 야수의 힘을 완전히 해방한다.','active','beast_tamer',1,2,20, 0,0,0,0,0,0,'damage_bonus',1.5),
-- spirit_dancer
('dancer_step',  '검무의 경지',    '검무의 경지에 다다라 몸이 바람처럼 가볍다.','passive','spirit_dancer',1,1,0, 0,0,0.09,0,0,0,'damage_bonus',0),
('dancer_spd',   '신법의 빠름',    '선녀의 춤처럼 빠른 발놀림.','passive','spirit_dancer',5,1,0, 0,0,0,0.07,0,0,'damage_bonus',0),
('dancer_dance', '백팔검무',       '백팔 가지 검무로 적을 압도한다.','active','spirit_dancer',1,2,20, 0,0,0,0,0,0,'damage_bonus',1.4),
-- taoist
('taoist_mp',    '도의 이해',      '도를 깨달아 법력이 깊어진다.','passive','taoist',1,1,0, 0,0,0,0,0,0.08,'damage_bonus',0),
('taoist_hp',    '음양의 균형',    '음양을 조화롭게 유지하여 몸이 건강해진다.','passive','taoist',5,1,0, 0,0,0,0,0.08,0,'damage_bonus',0),
('taoist_law',   '태을진인법',     '태을진인의 선법으로 자신을 치유한다.','active','taoist',1,2,25, 0,0,0,0,0,0,'heal',0.3),
-- thunder_mage
('thunder_atk',  '뇌기감응',       '뇌기와 공명하여 공격력이 치솟는다.','passive','thunder_mage',1,1,0, 0.08,0,0,0,0,0,'damage_bonus',0),
('thunder_agi',  '번개의 속도',    '번개처럼 빠른 반응 속도를 얻는다.','passive','thunder_mage',5,1,0, 0,0,0.07,0,0,0,'damage_bonus',0),
('thunder_burst','오뢰천심결',     '오방의 번개를 한 곳에 모아 폭발시킨다.','active','thunder_mage',1,2,28, 0,0,0,0,0,0,'damage_bonus',1.7),
-- shadow_fox
('fox_agi',      '구미의 요술',    '여우 요술로 몸이 날쌔지고 교묘해진다.','passive','shadow_fox',1,1,0, 0,0,0.08,0,0,0,'damage_bonus',0),
('fox_spd',      '여우의 발',      '여우의 발재간으로 아무도 따라잡지 못한다.','passive','shadow_fox',5,1,0, 0,0,0,0.09,0,0,'damage_bonus',0),
('fox_illusion', '환영술',         '환영을 만들어 적의 판단을 흐린다.','active','shadow_fox',1,2,18, 0,0,0,0,0,0,'damage_bonus',1.3);

-- ── 무직 공용 스킬 ────────────────────────────────────────────
INSERT INTO skill_definitions
    (skill_key, name, description, skill_type, job_key, unlock_level, unlock_tier, mp_cost,
     atk_pct, def_pct, agi_pct, spd_pct, hp_pct, mp_pct, effect_type, effect_value)
VALUES
('jobless_balance','균형의 기운', '무직으로 쌓인 균형 잡힌 기운. 모든 능력이 조금씩 오른다.','passive','jobless',1,1,0, 0.03,0.03,0.03,0.03,0.03,0.03,'damage_bonus',0);

-- ============================================================
-- 17. 플레이어 보유 스킬
-- ============================================================
CREATE TABLE player_skills (
    id          SERIAL PRIMARY KEY,
    player_id   INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    skill_key   VARCHAR(50) NOT NULL,
    skill_level INTEGER DEFAULT 1,
    unlocked_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(player_id, skill_key)
);

-- ============================================================
-- 인덱스
-- ============================================================
CREATE INDEX idx_players_story     ON players(story_config_id);
CREATE INDEX idx_inventory_player  ON inventory(player_id);
CREATE INDEX idx_battles_player    ON battles(player_id);
CREATE INDEX idx_battles_active    ON battles(player_id, is_active);
CREATE INDEX idx_messages_player   ON game_messages(player_id, created_at DESC);
CREATE INDEX idx_memories_player   ON memories(player_id);
CREATE INDEX idx_npc_rel_player    ON npc_relationships(player_id);
CREATE INDEX idx_quests_player     ON quests(player_id, status);
