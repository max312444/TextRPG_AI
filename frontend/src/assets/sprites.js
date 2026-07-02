// 픽셀 아트 팔레트 — 각 문자 → CSS 색상 (null = 투명)
export const PALETTE = {
  '.': null, ' ': null,
  'k': '#100820',  // 외곽선
  'K': '#050010',  // 진한 외곽선
  'O': '#ff7722',  // 주황 (요호 털)
  'o': '#cc4400',  // 어두운 주황 (주둥이)
  'e': '#00ddff',  // 청록 눈
  'E': '#aaeeff',  // 눈 하이라이트
  'p': '#aa55ff',  // 보라 (마력)
  'P': '#6600cc',  // 진한 보라
  'w': '#f8f8ff',  // 흰색 (꼬리)
  'W': '#ccccdd',  // 연회색
  'c': '#9ac5b8',  // 연옥색 (강시 피부)
  'C': '#6a9588',  // 어두운 옥색
  'd': '#1a0830',  // 진한 로브
  'D': '#0a0418',  // 매우 어두운 로브
  'y': '#ffcc22',  // 금색/황금
  'Y': '#eeaa00',  // 어두운 금색
  'r': '#ff4444',  // 빨강
  'R': '#cc1100',  // 어두운 빨강 (마교 불꽃)
  'n': '#ffaa77',  // 피부색
  'N': '#dd8855',  // 어두운 피부
  'x': '#2d1040',  // 어두운 실루엣
  'X': '#1a0828',  // 더 어두운 실루엣
  'g': '#33cc66',  // 초록 (고블린)
  'G': '#116633',  // 어두운 초록
  'v': '#cc44ff',  // 보라색 빛
  'b': '#4488ff',  // 파랑
  'B': '#2255cc',  // 어두운 파랑
  'f': '#ff8800',  // 불꽃 주황
  'F': '#ff3300',  // 불꽃 빨강
}

// 각 스프라이트: 16행 × 16열 문자열 배열
// (각 문자 1픽셀, PALETTE 참조)
export const SPRITES = {

  // ── 요호 (九尾狐) ─────────────────────────────
  yoho: [
    '....kk....kk....',
    '...kOOk..kOOk...',
    '..kOOOkkkkOOOk..',
    '..kOOOOOOOOOOk..',
    '.kOOOOOOOOOOOOk.',
    '.kOOeOOOOOeOOOk.',
    '.kOOEeOOOeEOOOk.',
    '.kOOOOOOOOOOOOk.',
    '.kOOOooooOOOOOk.',
    '.kOOOooooOOOOOk.',
    '.kOOOOOOOOOOOOk.',
    '.kpOOOOOOOOOOpk.',
    'kpwwwwwwwwwwwwpk',
    'kpwwwwwwwwwwwwpk',
    '.kpwwwwwwwwwwpk.',
    '..kppppppppppk..',
  ],

  // ── 강시 (殭屍) ───────────────────────────────
  gangsi: [
    '.....kkkkkk.....',
    '....kcccccck....',
    '...kccYcccck....',
    '...kccYYccck....',
    '....kcEccEck....',
    '....kcccccck....',
    '.....kkkkkk.....',
    '....kddddddk....',
    '...kdddddddddk..',
    'kdddddddddddddk.',
    'kdddddddddddddk.',
    '...kdddddddddk..',
    '....kdddddddk...',
    '....kdddddddk...',
    '....kdkcckdk....',
    '....kdk..kdk....',
  ],

  // ── 마교 교도 ─────────────────────────────────
  demon_cultist: [
    '.....kdddddk....',
    '....kddddddddk..',
    '...kdddddddddk..',
    '...kddnnnnndddk.',
    '...kddnRnnRnddk.',
    '...kddnnnnnnddk.',
    '....kddddddddkk.',
    '...kddddddddddk.',
    '..kddRddddddRddk',
    '..kddRRddddRRddk',
    '.kddddRRddRRdddk',
    '.kdRRRdddddddRRk',
    'kRRRddddddddddRR',
    'kRRRddddddddddRR',
    '.kRRRddddddRRRk.',
    '..kRRRRRRRRRRk..',
  ],

  // ── 황금 독사 ─────────────────────────────────
  golden_snake: [
    '................',
    '..kkkk..........',
    '.kyyyyk.........',
    '.kyryryk........',
    'kyyyyyyyyk......',
    'kyyyyyyyyyyk....',
    '.kyyyyyyyyyyyyk.',
    '..kyyyyyyyyyyyk.',
    '...kyyyyyyyyyyk.',
    '....kyyyyyyyk...',
    '.....kyyyyyk....',
    '.....kyyyyk.....',
    '......kyyyk.....',
    '.......kyyk.....',
    '........kyk.....',
    '.........kk.....',
  ],

  // ── 고블린 ────────────────────────────────────
  goblin: [
    '....kkkkkkkk....',
    '...kggggggggk...',
    '..kggggggggggk..',
    '..kggyEggyEggk..',
    '..kgggggggggggk.',
    '...kggggggggk...',
    '....kkkkkkkk....',
    '...kGgggggGgk...',
    '..kGgggggggGgk..',
    '.kGgggggggggGgk.',
    '.kGgggggggggGgk.',
    '.kGgggggggggGgk.',
    '..kGgggggggGgk..',
    '...kGgggggGgk...',
    '...kGkk..kGkk...',
    '...kGk....kGk...',
  ],

  // ── 해골 ──────────────────────────────────────
  skeleton: [
    '....kkkkkk......',
    '...kwwwwwwk.....',
    '..kwwwwwwwwk....',
    '..kwwkwwwkwwk...',
    '..kwwkwwwkwwk...',
    '..kwwwwwwwwk....',
    '..kWwkWWWkWwk...',
    '...kWWkWWkWWk...',
    '....kkkkkkkk....',
    '...kwwwwwwwk....',
    '.kwwkwwwwwwkwwk.',
    '.kwwkwwwwwwkwwk.',
    '..kWWkwwwwkWWk..',
    '..kWWkwwwwkWWk..',
    '...kwwk..kwwk...',
    '...kwwk..kwwk...',
  ],

  // ── 기본 적 (미분류) ───────────────────────────
  default_enemy: [
    '....kkkkkkkk....',
    '...kxxxxxxxxk...',
    '..kxxxxxxxxxxk..',
    '.kxxxxRxxxRxxxk.',
    '.kxxxxRxxxRxxxk.',
    '.kxxxxxxxxxxxxk.',
    '..kxxxxxxxxxxk..',
    '...kxxxxxxxxk...',
    '...kxxxx.xxxxk..',
    '..kxxxxxx.xxxxk.',
    '.kxxxxxxxxxx.xk.',
    'kxxxxxxxxxxx.xxk',
    '.kxxxxxxxxxxx.k.',
    '..kxxxxxxxxkk...',
    '...kxxkk.kxk....',
    '...kxk...kxk....',
  ],

}

// monster_key → sprite key 매핑 (DB 실제 키 기준)
export function resolveSprite(monsterKey) {
  if (!monsterKey) return 'default_enemy'
  const k = monsterKey.toLowerCase()
  // 여우/요호 계열
  if (k.includes('fox') || k.includes('nine_tail') || k.includes('yoho')) return 'yoho'
  // 강시 계열
  if (k.includes('ghost_warrior') || k.includes('gangsi') || k.includes('jiangshi')) return 'gangsi'
  // 마교 계열 (어둠, 혈교, 천마교, cultist)
  if (k.includes('cultist') || k.includes('dark_disciple') || k.includes('dark_warrior')
    || k.includes('blood') || k.includes('cheonma') || k.includes('maggyo')) return 'demon_cultist'
  // 뱀 계열
  if (k.includes('serpent') || k.includes('snake') || k.includes('viper')) return 'golden_snake'
  // 고블린
  if (k.includes('goblin')) return 'goblin'
  // 해골 계열
  if (k.includes('skeleton') || k.includes('skull')) return 'skeleton'
  return 'default_enemy'
}
