/** 화면 글(한국어, 영어, 중국어). 숫자나 이름이 들어가는 글은 함수로 둔다. */
import { hhmm, josa } from './util.js';

export const LANGS = { ko: '한국어', en: 'English', zh: '中文' };

const comma = (n) => n.toLocaleString('en-US');
const meals = (p) => p.stops.filter((s) => s.kind === 'meal').length, sights = (p) => p.stops.length - meals(p);
const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

const ko = {
  stops: (p) => `관광지 ${sights(p)}곳${meals(p) ? `, 식사 ${meals(p)}번` : ''}`,
  title: '제주 맞춤형 AI 여행 비서', reset: '새로 만들기', language: '언어', apply: '적용', close: '닫기', back: '목록으로',
  list: (xs) => xs.join(', '), comma: ', ', gap: ' ', sentences: (xs) => xs.map((x) => (/[.!?]$/.test(x) ? x : `${x}.`)).join(' '),
  won: (n) => (n ? `${comma(n)}원` : '무료'), cash: (n) => `${comma(n)}원`, wonUnit: '원',
  span: (m) => [m >= 60 && `${Math.floor(m / 60)}시간`, (m % 60 || m < 60) && `${m % 60}분`].filter(Boolean).join(' '), shortSpan: (m) => (m < 60 ? `${m}분` : ko.span(m)), driveMin: (m) => `차로 ${ko.span(m)}`,
  range: (a, b) => `${a}~${b}`, until: (x) => `${x}까지`, to: (x) => `~${x}`, hour: (n) => `${n}시`, clock: '현재', sunsetAt: (x) => `일몰 ${x}`, limitName: '희망 종료 시각',
  day: (iso) => { const d = new Date(`${iso}T00:00`); return `${d.getMonth() + 1}월 ${d.getDate()}일 ${'일월화수목금토'[d.getDay()]}요일`; }, dayShort: (iso) => { const d = new Date(`${iso}T00:00`); return `${d.getMonth() + 1}월 ${d.getDate()}일(${'일월화수목금토'[d.getDay()]})`; }, today: '오늘', tomorrow: '내일',
  count: { adults: (n) => `어른 ${n}명`, children: (n) => `아이 ${n}명` }, party: (a, c) => [a && ko.count.adults(a), c && ko.count.children(c)].filter(Boolean).join(', '), people: (n) => `${n}명`,
  island: '제주 전체', none: '없음', unset: '미정', yesno: { true: '예', false: '아니요' }, without: (x) => `${x} 제외`, lastStop: '마지막 장소에서 종료',
  rain: (x) => `비 ${x}mm`, wind: (x) => `바람 ${x}m/s`, temp: (x) => `${x}도`,

  // 조건
  understood: '여행 조건', pressToChange: '눌러서 변경', changeAll: '조건 변경', guess: '기본값', guessed: '(기본값)', changedTag: '변경됨', moreHint: '예산, 식사, 걷기',
  guessNote: '입력하신 내용에 없어 기본값을 넣었습니다.', applyAgain: '이 조건으로 다시 만들기', moreToSet: '상세 조건', timeOf: { start: '출발 시각', end: '종료 시각' },
  field: { day: '날짜', time: '시간', now: '현재 시각', start: '출발', trip: '출발과 도착', start_place: '출발지', end: '종료', finish: '도착지', regions: '지역', away: '제외할 지역', people: '인원', adults: '어른', children: '아이', weather: '날씨', interests: '취향', avoid: '제외할 곳', budget: '예산', pace: '일정 여유', more: '상세 조건', lunch: '점심', dinner: '저녁', food: '원하는 메뉴', food_at: '끼니별 메뉴', food_avoid: '못 먹는 음식', indoor_only: '실내만', easy_walk: '많이 걷지 않기', thrifty: '비용 아끼기', ways: '여행 방식' },
  meal: { auto: '시간이 맞으면 포함', yes: '포함', no: '제외' },
  regionNote: '선택하지 않으면 제주 전체에서 찾습니다.', budgetNote: '전체 인원의 입장료와 식비를 합한 금액입니다.',

  // 안내판
  board: {
    title: (regions) => `${regions.length ? ko.list(regions.map((r) => ko.regionTitle[r])) : '제주'} 당일 일정`,
    facts: (p, name) => [ko.stops(p), p.totals.travel && `이동 ${ko.span(p.totals.travel)}`, `${hhmm(p.finish.t)} ${p.finish.id ? `${name(p.finish.id)} 도착` : '종료'}`].filter(Boolean),
    ok: (n) => `${n}개 항목 검증 완료`, bad: (n, bad) => `${n}개 항목 중 ${bad}개 확인 필요`,
    making: '일정을 만들고 있습니다', failed: '일정을 만들지 못했습니다', empty: '아직 일정이 없습니다', emptyNote: '원하는 여행을 입력하거나 조건을 선택하면 여기에 일정이 표시됩니다.',
    weather: (x, said) => (said ? `${x}. 말씀하신 날씨를 기준으로 짰습니다.` : `예보 ${x}`), noForecast: '날씨 예보가 아직 나오지 않은 날입니다.',
  },
  step: { read: '요청 분석', search: '관광지 검색', plan: '일정 생성', check: '일정 검증', say: '안내문 작성' },
  stepNote: { read: () => '인원, 지역, 시간, 날씨', search: (n) => `관광지 ${n}곳에서 선별`, plan: () => '운영시간과 이동시간 반영', check: () => '시간과 비용 재확인', say: () => '추천 이유 정리' },
  steps: { read: '요청을 분석하고 있습니다', search: '관광지를 찾고 있습니다', plan: '일정을 짜고 있습니다', check: '일정을 검증하고 있습니다', say: '안내문을 쓰고 있습니다' },
  noPlan: { past: '종료 시각이 이미 지났습니다. 종료 시각을 늦추거나 날짜를 변경해 주세요.', order: '종료 시각이 출발 시각보다 빠릅니다. 시간을 다시 선택해 주세요.', none: '조건에 맞는 관광지가 없습니다. 시간이나 지역을 넓혀 주세요.', empty: '되돌린 시점에는 일정이 없었습니다.' },

  // 시간표
  times: { title: (iso) => `${ko.dayShort(iso)} 일정`, later: () => '첫 장소의 운영시간에 맞춰 출발', back: '복귀', onward: '도착지로 이동', late: (x) => `${x} 초과`, sunset: (x) => `일몰 ${x}` },
  news: { swap: (a, b) => `${a}${josa(a, '을', '를')} ${b}${josa(b, '으로', '로')} 변경했습니다.`, add: (x) => `${x}${josa(x, '을', '를')} 추가했습니다.`, remove: (x) => `${x}${josa(x, '을', '를')} 뺐습니다.`, moved: (n) => `${n}곳의 방문 시간이 바뀌었습니다.`, cost: (x, up, all) => `총비용은 ${x} ${up ? '늘어난' : '줄어든'} ${all}입니다.`, arrive: (x, to) => (to ? `${to} 도착은 ${x}입니다.` : `종료는 ${x}입니다.`) },
  leave: (x) => `${x} 출발`, arrive: (x) => `${x} 도착`, spare: (x) => `${x} 여유`, undo: '되돌리기', isNew: '추가됨', moved: (x) => `${x}에서 변경`, longer: (x) => `${x} 연장`, shorter: (x) => `${x} 단축`,
  mealOf: { lunch: '점심', dinner: '저녁' }, status: { done: '방문 완료', now: '현재 위치' }, booking: { required: '사전 예약 필수', recommended: '사전 예약 권장' },
  fee: { ticket: '입장료', meal: '식비', free: '입장 무료', unknown: '요금 확인 필요', line: (label, all, n, each) => `${label} ${n > 1 ? `${n}명 ` : ''}${all}${each.length ? ` (${each.map(([who, x]) => `${who} ${x}`).join(', ')})` : ''}` },
  openHours: (a, b, last, shop) => `${shop ? '영업' : '운영'} ${a}~${b}${last ? `, ${shop ? '주문' : '입장'} 마감 ${last}` : ''}`, always: '상시 개방', daylight: '일출부터 일몰까지', shut: '휴관 중', lastEntry: (x) => `입장 마감 ${x}`,
  whyLabel: '추천 이유', whyText: (codes) => codes.map((c) => (c.startsWith('interest:') ? `취향(${ko.interest[c.slice(9)]})` : ko.why[c])).join(', '),
  why: { asked: '직접 요청', food: '원하는 메뉴', kids_food: '아이가 먹기 좋은 메뉴', rain_ok: '비가 와도 관람 가능', wind_ok: '바람이 불어도 관람 가능', before_rain: '비 오기 전 야외 관람', easy_walk: '걷기 편함', kids: '아이와 가기 좋음', near: '앞 장소와 가까움', popular: '제주 대표 관광지' },
  swap: '바꾸기', remove: '빼기', more: '상세보기', add: '추가', addAnyway: '그래도 추가', addAgain: '다시 추가', swapOf: (x) => `${x} 바꾸기`, did: { remove: (a) => `${a} 빼기`, add: (a) => `${a} 추가`, swap: (a, b) => `${a}${josa(a, '을', '를')} ${b}${josa(b, '으로', '로')} 변경`, undo: '되돌리기' },
  altsOf: (x) => `${x} 대신 갈 만한 곳`, altsNote: '다른 일정은 그대로 두고 바꿀 수 있는 곳입니다.', noAlts: '이 시간에 바꿀 수 있는 곳이 없습니다.', choose: '선택', keepIt: '바꾸지 않기', fromHere: (m) => (m ? `앞 장소에서 차로 ${m}분` : '앞 장소 바로 옆'), costDiff: (d, x) => (d ? `비용 ${x} ${d < 0 ? '감소' : '추가'}` : '비용 동일'),
  totals: { travel: '이동', visit: '관람과 식사', tickets: '입장료', meals: '식비', cost: '총비용' }, totalOf: (who) => `총비용(${who})`, budgetLeft: (x) => `예산에서 ${x} 남습니다.`, budgetOver: (x) => `예산을 ${x} 초과합니다.`, costNote: '입장료와 식비 기준이며 교통비는 포함되지 않습니다.',
  photoBy: (a, l) => `사진 ${a}, ${l}`, photoOf: (a) => `사진 ${a}`, menuPhoto: '메뉴 예시',
  driver: { open: '기사에게 보여 주기', copy: '주소 복사', copied: '복사했습니다', says: () => '' },

  // 지도
  map: '지도', fit: '내 일정', whole: '제주 전체', zoomIn: '확대', zoomOut: '축소', goWay: '이동 경로', backWay: '복귀 경로', startMark: '출발', endMark: '도착', bothMark: '출발과 도착',

  // 점검
  checks: '일정 검증', checkNote: '완성된 일정을 관광지 정보와 다시 대조한 결과입니다.', checkLine: (what, state) => `${what} ${state}`, ok: '이상 없음', bad: '확인 필요', care: '참고',
  check: { hours: '운영시간', travel: '이동시간', finish: '종료 시각', weather: '날씨', cost: '비용', repeat: '중복 방문', walking: '보행' },
  checked1: {
    hours: (p, name) => {
      const first = p.n > 1 ? `${p.n}곳 모두 운영시간 안에 방문합니다.` : '운영시간 안에 방문합니다.', who = p.tight && name(p.tight.id);
      return who ? `${first} ${p.n > 1 ? '가장 빠듯한 ' : ''}${who}${p.tight.room ? `도 ${ko.span(p.tight.room)} 여유가 있습니다.` : `${josa(who, '은', '는')} 여유 시간이 없습니다.`}` : first;
    },
    travel: (p) => (!p.legs ? '차로 이동하는 구간이 없습니다.' : p.legs === 1 ? `이동 1회, ${ko.span(p.total)}을 일정에 반영했습니다.` : `이동 ${p.legs}회, 총 ${ko.span(p.total)}을 일정에 모두 반영했습니다.`),
    finish: (p, name) => {
      const end = p.place ? `${hhmm(p.at)}에 ${name(p.place)}에` : `마지막 방문이 ${hhmm(p.at)}에`;
      return p.room ? `${end} ${p.place ? '도착해' : '끝나'} ${hhmm(p.deadline)}까지 ${ko.span(p.room)} 남습니다.` : `${end} 딱 맞춰 ${p.place ? '도착합니다' : '끝납니다'}.`;
    },
    weather: (p) => (p.wet ? `비가 오는 시간에 방문하는 ${p.wet}곳은 비가 와도 관람할 수 있습니다.` : '날씨 때문에 방문하기 어려운 곳이 없습니다.'),
    cost: (p) => `${ko.party(p.adults, p.children)}의 입장료와 식비를 다시 계산한 금액도 ${comma(p.total)}원입니다.${p.budget == null ? '' : p.budget > p.total ? ` 예산에서 ${comma(p.budget - p.total)}원 남습니다.` : ' 예산과 같은 금액입니다.'}`,
    repeat: () => '같은 곳을 두 번 방문하지 않습니다.',
    walking: () => '걷기 힘든 곳이 없습니다.',
  },
  asked: { rain: (n) => `${n}${josa(n, '은', '는')} 비를 피하기 어렵지만 요청하셔서 포함했습니다.`, steps: (n) => `${n}${josa(n, '은', '는')} 걷기 힘든 곳이지만 요청하셔서 포함했습니다.` },
  wrong: { outside: (n) => `${n} 운영시간 아님`, closed: (n) => `${n} 휴무일`, travel: (n, b) => `${n}까지 ${b.need}분 걸리는데 ${b.gap}분뿐임`, finish: (n, b) => `${b.over}분 늦게 끝남`, rain: (n) => `${n}에 비`, wind: (n) => `${n}에 강한 바람`, sum: () => '합계 불일치', over: (n, b) => `예산 ${comma(b.over)}원 초과`, repeat: (n) => `${n} 두 번`, steps: (n) => `${n}${josa(n, '은', '는')} 걷기 힘든 곳` },
  leftOut: '일정에서 제외한 관광지',
  whyNot: { closed_now: '휴관 기간', closed_weekday: '정기 휴무일', closed_monthly: '이달 휴무일', closed_holiday: '명절, 공휴일 휴무', user: '직접 제외한 곳', hours: '운영시간 또는 입장 마감 이후', rain: '비가 와서 제외한 야외 관광지', wind: '강풍으로 제외', dark: '일몰 이후', indoor_only: '야외 관광지', partly: '일부 야외인 관광지', steps: '걷기 힘든 곳', avoid: '제외를 요청한 유형', kids: '어린아이와 가기 어려움', budget: '예산 초과', time: '이동과 관람 시간 부족', no_room: '남은 시간 부족', less_fit: '다른 관광지가 조건에 더 맞음', region: '선택한 지역 밖', clash: '다른 일정과 시간 겹침' },

  // 관광지 자료
  all: '전체', placeCount: (n) => `관광지 ${n}곳`, placeInfo: '상세 정보', adultFee: (x) => `어른 ${x}`, addTo: '일정에 추가', inPlan: (x) => `${x} 방문 예정`,
  setting: { indoor: '실내', outdoor: '야외', mixed: '실내와 야외' }, rainFit: { fine: '관람 가능', partial: '일부 구간만 관람 가능', bad: '관람하기 어려움' }, stroller: { ok: '이용 가능', partial: '일부 구간만 가능', no: '이용하기 어려움', unknown: '확인 필요' }, walking: { easy: '걷기 편함', some: '걷기 힘든 구간이 조금 있음', hard: '걷기 힘든 곳' },
  info: { hours: '운영시간', closed: '휴무일', break: '브레이크 타임', stay: '소요시간', area: '지역', address: '주소', phone: '전화', kids: '아이 동반', stroller: '유모차', walking: '보행', rain: '비 오는 날', notice: '유의사항', menu: '대표 메뉴', lastOrder: '마지막 주문' }, noClosing: '연중무휴',
  tip: '방문 팁', site: '공식 홈페이지', origin: '출처', checked: (d) => `${d} 확인`, help: '여행 안내가 필요하면 관광통역안내전화 1330으로 문의하세요. 24시간 운영합니다.',

  wx: { forecast: '예보대로', clear: '맑음', cloudy: '흐림', rain: '비', 'rain-pm': '오후부터 비', wind: '강풍' }, wxCast: (x) => `${x}, 예보`, wxNone: '예보 없음', weatherNote: '날씨를 고르면 예보 대신 그 날씨로 짭니다.', weatherCredit: '날씨 예보',
  meal1: '음식점', perPerson: '1인', each: (x) => `1인 ${x}`, minPeople: (n) => `${n}인부터 주문`, askShop: '가게에 문의', askDays: (x) => `${x}요일은 쉴 수 있어 전화 확인`, shopNote: '메뉴와 가격, 영업시간은 가게 사정으로 바뀔 수 있으니 방문 전에 전화로 확인하세요.',
  retime: (x) => `지금(${x})부터 다시 짜기`, sizeBig: '글자 크게', sizeNormal: '글자 보통', reload: '다시 불러오기', tooMany: '요청이 많아 잠시 쉬어 갑니다. 1분 뒤에 다시 보내 주세요.', paceSaid: { relaxed: '여유로운 일정', packed: '알찬 일정' },
  about: ['이동시간은 자동차 기준 예상 시간입니다.', (d) => `운영시간과 요금은 ${d} 기준이며 바뀔 수 있으니 방문 전에 확인하세요.`],
  credits: '사진, 지도, 글꼴 출처', mapCredit: '지도와 도로', fontCredit: '제목 글꼴은 제주특별자치도의 제주고딕, 본문 글꼴은 Noto Sans입니다.', photoNote: '사진은 화면 크기에 맞게 줄이거나 잘라 표시합니다. 변경 금지 조건의 사진은 자르지 않습니다. 음식 사진은 메뉴 예시입니다.', noPhotos: '사진이 없습니다.',

  // 대화와 첫 화면
  talk: { mine: '요청', changed: '조건 변경', answer: '답변', next: '이어서 요청하기', ph: '요청이나 질문 입력', before: (n) => `이전 대화 ${n}개` },
  again: '한국어로 말해 줘', send: '보내기', stop: '멈춤', stopped: '답변을 멈췄습니다.', failed: '연결이 끊겼습니다. 인터넷 연결을 확인한 뒤 다시 보내 주세요.', broken: '처리할 수 없는 요청입니다.', lost: '이전 일정이 만료되었습니다. 여행 조건을 다시 입력해 주세요.',
  first: { title: '제주 당일 여행 일정 만들기', sub: '인원, 지역, 시간, 예산, 취향을 편하게 적어 주세요. 운영시간과 이동시간에 맞춰 일정을 짜 드립니다.', ph: '예: 부모님과 서귀포에서 오후 6시까지 천천히 다니고 싶어요', go: '일정 만들기', egs: '예시로 만들어 보기', pick: '조건 직접 선택하기', sample: '일정 예시', sampleOf: (x) => x },

  // 낱말
  regionTitle: { 'jeju-si': '제주시', east: '제주 동부', south: '서귀포와 중문', west: '제주 서부' },
  region: { 'jeju-si': '제주시', east: '동부', south: '서귀포와 중문', west: '서부' },
  interest: { kids: '아이와 가기 좋은 곳', nature: '자연 풍경', sea: '바다', walk: '산책', hiking: '오름과 등산', history: '역사', culture: '문화', art: '미술', 'media-art': '미디어아트', science: '과학', animals: '동물', plants: '꽃과 식물', food: '먹거리', cafe: '차와 카페', shopping: '시장과 쇼핑', photo: '사진', activity: '몸으로 하는 체험', healing: '조용한 휴식', 'local-life': '현지 분위기' },
  avoid: { museum: '박물관과 전시관', walk: '많이 걷는 곳', outdoor: '야외', sea: '바다', shopping: '시장과 쇼핑', activity: '몸으로 하는 체험', hiking: '오름과 등산' },
  food: { pork: '돼지고기', seafood: '해산물', noodle: '국수', vegetarian: '채식', chicken: '닭고기', beef: '소고기' },
  pace: { relaxed: '여유롭게', normal: '보통', packed: '알차게' },
  mealSaid: { lunch: { yes: '점심 꼭', no: '점심 빼기' }, dinner: { yes: '저녁 꼭', no: '저녁 빼기' } },
  category: { museum: '박물관', coast: '해안', garden: '정원', gallery: '미술관', beach: '해수욕장', 'media-art': '미디어아트', forest: '숲', waterfall: '폭포', market: '시장', oreum: '오름', park: '공원', 'theme-park': '테마파크', heritage: '유적', aquarium: '수족관', island: '섬', cave: '동굴', village: '민속마을' },
  kids: ['맞지 않음', '큰 아이라면 괜찮음', '아이와 가기 좋음', '아이가 특히 좋아함'],
  season: (a, b) => ko.between(ko.monthDay(...a), ko.monthDay(...b)),
  monthDay: (m, d) => `${m}월 ${d}일`,
  between: (a, b) => `${a}부터 ${b}까지`,
  adultChild: (a, c) => `어른 ${a}, 어린이 ${c}`,
  weekdays: ['월', '화', '수', '목', '금', '토', '일'],
  everyWeek: (xs) => `매주 ${xs.join(', ')}요일`,
  everyMonth: (n, d) => `매월 ${['첫째', '둘째', '셋째', '넷째'][n - 1]} ${d}요일`,
  feast: { '01-01': '1월 1일', seollal: '설날', chuseok: '추석' },
  ifHoliday: { next: '쉬는 요일이 공휴일이면 문을 열고 그다음 평일에 쉼', open: '쉬는 요일이 공휴일이면 문을 엶' },
};

const en = {
  stops: (p) => `${plural(sights(p), 'place')}${meals(p) ? `, ${plural(meals(p), 'meal')}` : ''}`,
  title: 'Jeju AI Travel Copilot', reset: 'Start over', language: 'Language', apply: 'Set', close: 'Close', back: 'All places',
  list: (xs) => xs.join(', '), comma: ', ', gap: ' ', sentences: (xs) => xs.map((x) => (/[.!?]$/.test(x) ? x : `${x}.`)).join(' '),
  won: (n) => (n ? `₩${comma(n)}` : 'free'), cash: (n) => `₩${comma(n)}`, wonUnit: 'won',
  span: (m) => [m >= 60 && `${Math.floor(m / 60)} h`, (m % 60 || m < 60) && `${m % 60} min`].filter(Boolean).join(' '), shortSpan: (m) => (m < 60 ? `${m} min` : en.span(m)), driveMin: (m) => `${en.span(m)} by car or taxi`,
  range: (a, b) => `${a} to ${b}`, until: (x) => `until ${x}`, to: (x) => `to ${x}`, hour: (n) => `${n}:00`, clock: 'Now', sunsetAt: (x) => `sunset ${x}`, limitName: 'The time you want to finish by',
  day: (iso) => new Date(`${iso}T00:00`).toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' }), dayShort: (iso) => new Date(`${iso}T00:00`).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' }), today: 'Today', tomorrow: 'Tomorrow',
  count: { adults: (n) => plural(n, 'adult'), children: (n) => plural(n, 'child', 'children') }, party: (a, c) => [a && en.count.adults(a), c && en.count.children(c)].filter(Boolean).join(', '), people: (n) => `${n}`,
  island: 'the whole island', none: 'none', unset: 'not set', yesno: { true: 'yes', false: 'no' }, without: (x) => `no ${x}`, lastStop: 'End at the last stop',
  rain: (x) => `rain ${x} mm`, wind: (x) => `wind ${x} m/s`, temp: (x) => `${x}°C`,

  understood: 'Trip details', pressToChange: 'Press to change', changeAll: 'Change', guess: 'default', guessed: ' (default)', changedTag: 'changed', moreHint: 'budget, meals',
  guessNote: 'You did not mention this, so we used a default.', applyAgain: 'Make the itinerary again', moreToSet: 'More choices', timeOf: { start: 'Leave at', end: 'Finish by' },
  field: { day: 'Date', time: 'Time', now: 'Time now', start: 'Start', trip: 'Start and end', start_place: 'Start from', end: 'Finish', finish: 'Go back to', regions: 'Area', away: 'Areas to skip', people: 'Who', adults: 'Adults', children: 'Children', weather: 'Weather', interests: 'You like', avoid: 'You want to avoid', budget: 'Budget', pace: 'Pace', more: 'More details', lunch: 'Lunch', dinner: 'Dinner', food: 'Food you want', food_at: 'Food for each meal', food_avoid: 'Food you cannot eat', indoor_only: 'Indoors only', easy_walk: 'Little walking', thrifty: 'Low cost', ways: 'How you travel' },
  meal: { auto: 'If it fits', yes: 'Yes', no: 'No' },
  regionNote: 'If you choose nothing, we look all over the island.', budgetNote: 'Tickets and meals for everyone together.',

  board: {
    title: (regions) => `Day trip in ${regions.length ? regions.map((r) => en.regionTitle[r]).join(' and ') : 'Jeju'}`,
    facts: (p) => [en.stops(p), p.totals.travel && `${en.span(p.totals.travel)} drive`, `${p.finish.id === p.start.id ? 'back' : 'ends'} ${hhmm(p.finish.t)}`].filter(Boolean),
    ok: (n) => `${n} checks passed`, bad: (n, bad) => `${bad} of ${n} checks ${bad === 1 ? 'has' : 'have'} a problem`,
    making: 'Making your itinerary', failed: 'We could not make a itinerary', empty: 'No itinerary yet', emptyNote: 'Write about your trip or choose the details, and your itinerary will appear here.',
    weather: (x, said) => (said ? `${x}, as you told us` : `Forecast: ${x}`), noForecast: 'There is no weather forecast for this day yet.',
  },
  step: { read: 'Read your message', search: 'Find places', plan: 'Make the itinerary', check: 'Check it again', say: 'Write the answer' },
  stepNote: { read: () => 'who, when and where', search: (n) => `from ${n} places`, plan: () => 'to fit opening hours and travel time', check: () => 'times and costs against our data', say: () => 'why these places were chosen' },
  steps: { read: 'Reading your message', search: 'Finding places', plan: 'Making the itinerary', check: 'Checking it again', say: 'Writing the answer' },
  noPlan: { past: 'The finishing time has already passed. Please choose a later time or another day.', order: 'The finishing time is before the starting time. Please change one of them.', none: 'No place fits these details. Please try a longer time or a wider area.', empty: 'There was no itinerary at that point.' },

  times: { title: (iso) => `Itinerary for ${en.dayShort(iso)}`, later: () => 'Leave later, to match when the first place opens', back: 'The way back', onward: 'Last ride', late: (x) => `${x} late`, sunset: (x) => `sunset at ${x}` },
  news: { swap: (a, b) => `${b} replaces ${a}.`, add: (x) => `Added ${x}.`, remove: (x) => `Removed ${x}.`, moved: (n) => `${plural(n, 'stop')} moved to a new time.`, cost: (x, up, all) => `The cost is ${x} ${up ? 'more' : 'less'}, ${all} in total.`, arrive: (x, to) => (to ? `You arrive at ${to} at ${x}.` : `You finish at ${x}.`) },
  leave: (x) => `Leave ${x}`, arrive: (x) => `Arrive at ${x}`, spare: (x) => `${x} to spare`, undo: 'Undo', isNew: 'new', moved: (x) => `was ${x}`, longer: (x) => `${x} longer`, shorter: (x) => `${x} shorter`,
  mealOf: { lunch: 'Lunch', dinner: 'Dinner' }, status: { done: 'visited', now: 'you are here' }, booking: { required: 'You must book ahead', recommended: 'It is better to book ahead' },
  fee: { ticket: 'Tickets', meal: 'Meals', free: 'Free entry', unknown: 'Price not confirmed', line: (label, all, n, each) => `${label} ${all}${n > 1 ? ` for ${n}` : ''}${each.length ? ` (${each.map(([who, x]) => who === en.perPerson ? `${x} each` : `${who === 'Adults' ? 'adult' : 'child'} ${x}`).join(', ')})` : ''}` },
  openHours: (a, b, last, shop) => `Open ${a} to ${b}${last ? `, last ${shop ? 'order' : 'entry'} ${last}` : ''}`, always: 'Always open', daylight: 'Daylight hours only', shut: 'Closed at the moment', lastEntry: (x) => `last entry ${x}`,
  whyLabel: 'Why', whyText: (codes) => { const x = codes.map((c) => (c.startsWith('interest:') ? `fits your wish for ${en.interest[c.slice(9)]}` : en.why[c])).join(', '); return `${x[0].toUpperCase()}${x.slice(1)}`; },
  why: { asked: 'you asked for it', food: 'the food you asked for', kids_food: 'easy for children to eat', rain_ok: 'fine in the rain', wind_ok: 'fine in strong wind', before_rain: 'outdoors, before the rain starts', easy_walk: 'easy to walk around', kids: 'good for children', near: 'close to the last stop', popular: 'popular with first-time visitors' },
  swap: 'Change', remove: 'Remove', more: 'Details', add: 'Add', addAnyway: 'Add anyway', addAgain: 'Add again', swapOf: (x) => `Change ${x}`, did: { remove: (a) => `Remove ${a}`, add: (a) => `Add ${a}`, swap: (a, b) => `${b} instead of ${a}`, undo: 'Undo' },
  altsOf: (x) => `Instead of ${x}`, altsNote: 'These places fit without breaking the rest of the itinerary.', noAlts: 'No other place fits at this time.', choose: 'Choose this', keepIt: 'Keep it as it is', fromHere: (m) => (m ? `${m} min by car from the last stop` : 'next to the last stop'), costDiff: (d, x) => (d ? `${x} ${d < 0 ? 'less' : 'more'} than now` : 'Costs the same as now'),
  totals: { travel: 'By car or taxi', visit: 'Time at the stops', tickets: 'Tickets', meals: 'Meals', cost: 'Total' }, totalOf: (who) => `Total for ${who}`, budgetLeft: (x) => `${x} of your budget is left.`, budgetOver: (x) => `This is ${x} over your budget.`, costNote: 'Tickets and meals only. Taxi or car costs are not included.',
  photoBy: (a, l) => `Photo: ${a}, ${l}`, photoOf: (a) => `Photo: ${a}`, menuPhoto: 'example of the dish',
  driver: { open: 'Show to driver', copy: 'Copy the address', copied: 'Copied', says: (x) => `This says: Please take me to ${x}. The Korean address is below the name.` },

  map: 'Map', fit: 'My route', whole: 'Whole island', zoomIn: 'Zoom in', zoomOut: 'Zoom out', goWay: 'Going', backWay: 'Coming back', startMark: 'start', endMark: 'end', bothMark: 'start and end',

  checks: 'Checks', checkNote: 'We compared the finished itinerary with our data one more time.', checkLine: (what, state) => `${what}: ${state}`, ok: 'OK', bad: 'problem', care: 'please note',
  check: { hours: 'Opening hours', travel: 'Travel time', finish: 'Finishing time', weather: 'Weather', cost: 'Cost', repeat: 'No repeats', walking: 'Walking' },
  checked1: {
    hours: (p, name) => {
      const first = p.n > 1 ? `All ${p.n} stops are open when you visit.` : 'The stop is open when you visit.', who = p.tight && (p.n > 1 ? `The tightest one, ${name(p.tight.id)},` : 'It');
      return who ? `${first} ${who} ${p.tight.room ? `still has ${en.span(p.tight.room)} to spare.` : 'fits exactly, with no time to spare.'}` : first;
    },
    travel: (p) => (!p.legs ? 'There are no rides.' : p.legs === 1 ? `The one ride takes ${en.span(p.total)}, and the itinerary leaves enough time for it.` : `${p.legs} rides take ${en.span(p.total)} in total, and the itinerary leaves enough time for each.`),
    finish: (p, name) => `${p.place ? `You arrive at ${name(p.place)} at ${hhmm(p.at)}` : `The last visit ends at ${hhmm(p.at)}`}, ${p.room ? `${en.span(p.room)} before ${hhmm(p.deadline)}` : 'exactly on time'}.`,
    weather: (p) => (p.wet ? `You can still enjoy the ${p.wet > 1 ? `${p.wet} stops` : 'stop'} you visit in the rain.` : 'No stop is affected by the weather.'),
    cost: (p) => `We added up tickets and meals for ${en.party(p.adults, p.children)} again: ₩${comma(p.total)}.${p.budget == null ? '' : p.budget > p.total ? ` ₩${comma(p.budget - p.total)} of the budget is left.` : ' That is exactly the budget.'}`,
    repeat: () => 'You do not visit any place twice.',
    walking: () => 'No stop is hard to walk around.',
  },
  asked: { rain: (n) => `${n} is out in the rain, but it is included because you asked.`, steps: (n) => `${n} is hard to walk around, but it is included because you asked.` },
  wrong: { outside: (n) => `${n} is not open then`, closed: (n) => `${n} is closed that day`, travel: (n, b) => `${n} is ${b.need} min away, but there are only ${b.gap} min`, finish: (n, b) => `ends ${b.over} min late`, rain: (n) => `rain at ${n}`, wind: (n) => `strong wind at ${n}`, sum: () => 'the totals differ', over: (n, b) => `₩${comma(b.over)} over budget`, repeat: (n) => `${n} twice`, steps: (n) => `${n} is hard to walk around` },
  leftOut: 'Places we left out',
  whyNot: { closed_now: 'Closed during that period', closed_weekday: 'Closed on that day of the week', closed_monthly: 'Closed on that day of the month', closed_holiday: 'Closed for the holiday', user: 'You asked to leave it out', hours: 'Closed or past last entry by then', rain: 'Outdoors, hard to enjoy in the rain', wind: 'Unsafe or shut in strong wind', dark: 'It is dark by then', indoor_only: 'Outdoors', partly: 'Partly outdoors', steps: 'Hard to walk around', avoid: 'A kind of place you want to avoid', kids: 'Not suitable for small children', budget: 'Over the budget', time: 'Not enough time to get there and back', no_room: 'No time left for it', less_fit: 'Other places fit your trip better', region: 'Outside the area you chose', clash: 'At the same time as another stop' },

  all: 'All', placeCount: (n) => `${n} places`, placeInfo: 'Place details', adultFee: (x) => `adult ${x}`, addTo: 'Add to my itinerary', inPlan: (x) => `In your itinerary at ${x}`,
  setting: { indoor: 'indoors', outdoor: 'outdoors', mixed: 'indoors and outdoors' }, rainFit: { fine: 'Fine in the rain', partial: 'Only partly sheltered from the rain', bad: 'Hard to enjoy in the rain' }, stroller: { ok: 'Yes', partial: 'Some parts only', no: 'Difficult', unknown: 'Not confirmed' }, walking: { easy: 'Easy to walk around', some: 'A few harder stretches', hard: 'Hard to walk around' },
  info: { hours: 'Opening hours', closed: 'Closed', break: 'Break', stay: 'Usual stay', area: 'Area', address: 'Address', phone: 'Phone', kids: 'With children', stroller: 'Stroller', walking: 'Walking', rain: 'In the rain', notice: 'Good to know', menu: 'Main dish', lastOrder: 'Last order' }, noClosing: 'No regular closing day',
  tip: 'Tip', site: 'Official site', origin: 'Source', checked: (d) => `checked ${d}`, help: 'Need help on the road? Call 1330, the Korea travel hotline, 24 hours a day in English.',

  wx: { forecast: 'Use the forecast', clear: 'Clear', cloudy: 'Cloudy', rain: 'Rain', 'rain-pm': 'Rain in the afternoon', wind: 'Strong wind' }, wxCast: (x) => `${x} (forecast)`, wxNone: 'No forecast yet', weatherNote: 'Choose a weather to use it instead of the forecast.', weatherCredit: 'Weather forecast',
  meal1: 'Restaurant', perPerson: 'per person', each: (x) => `${x} per person`, minPeople: (n) => `orders for ${n} or more`, askShop: 'Ask the restaurant', askDays: (x) => `May be closed on ${x}, so call first`, shopNote: 'Menus, prices and hours can change. Please call before you go.',
  retime: (x) => `Replan from now (${x})`, sizeBig: 'Larger text', sizeNormal: 'Normal text', reload: 'Load again', tooMany: 'Too many requests. Please try again in a minute.', paceSaid: { relaxed: 'relaxed pace', packed: 'full day' },
  about: ['Travel times are estimates for driving.', (d) => `Opening hours and prices were checked on ${d} and can change. Please check before you go.`],
  credits: 'Photo, map and font credits', mapCredit: 'Map and roads', fontCredit: 'Korean headings use Jeju Gothic by Jeju Special Self-Governing Province. Other text uses Noto Sans.', photoNote: 'Photos are resized or cropped to fit the screen. Photos whose licence does not allow changes are not cropped. Food photos are examples of the dish.', noPhotos: 'No photos.',

  talk: { mine: 'You wrote', changed: 'You changed', answer: 'Answer', next: 'You can also say', ph: 'What would you like to change?', before: (n) => (n === 1 ? '1 earlier message' : `${n} earlier messages`) },
  again: 'Please say that in English', send: 'Send', stop: 'Stop', stopped: 'Stopped.', failed: 'The connection was lost. Check your internet connection and send it again.', broken: 'We cannot handle that request.', lost: 'This itinerary has expired. Please tell us about your trip again.',
  first: { title: 'Plan a day in Jeju', sub: 'Tell us who is going, where, until what time, your budget and what you like. We fit the day to opening hours and travel times.', ph: 'e.g. A slow day in Seogwipo with my parents until 6 pm', go: 'Make my itinerary', egs: 'Try an example', pick: 'Choose the details instead', sample: 'Sample itinerary', sampleOf: (x) => x },

  regionTitle: { 'jeju-si': 'Jeju City', east: 'eastern Jeju', south: 'Seogwipo and Jungmun', west: 'western Jeju' },
  region: { 'jeju-si': 'Jeju City', east: 'East', south: 'Seogwipo and Jungmun', west: 'West' },
  interest: { kids: 'good for children', nature: 'nature', sea: 'the sea', walk: 'walks', hiking: 'hiking', history: 'history', culture: 'culture', art: 'art', 'media-art': 'media art', science: 'science', animals: 'animals', plants: 'flowers and plants', food: 'food', cafe: 'tea and cafes', shopping: 'markets and shopping', photo: 'photos', activity: 'hands-on activities', healing: 'quiet rest', 'local-life': 'local life' },
  avoid: { museum: 'museums and galleries', walk: 'long walks', outdoor: 'outdoor places', sea: 'the sea', shopping: 'markets and shopping', activity: 'active rides', hiking: 'hiking' },
  food: { pork: 'pork', seafood: 'seafood', noodle: 'noodles', vegetarian: 'vegetarian', chicken: 'chicken', beef: 'beef' },
  pace: { relaxed: 'relaxed', normal: 'normal', packed: 'full' },
  mealSaid: { lunch: { yes: 'lunch included', no: 'no lunch' }, dinner: { yes: 'dinner included', no: 'no dinner' } },
  category: { museum: 'museum', coast: 'coast', garden: 'garden', gallery: 'gallery', beach: 'beach', 'media-art': 'media art', forest: 'forest', waterfall: 'waterfall', market: 'market', oreum: 'volcanic cone', park: 'park', 'theme-park': 'theme park', heritage: 'heritage site', aquarium: 'aquarium', island: 'island', cave: 'cave', village: 'folk village' },
  kids: ['Not suitable', 'Fine for older children', 'Good for children', 'A favourite with children'],
  season: (a, b) => en.between(en.monthDay(...a), en.monthDay(...b)),
  monthDay: (m, d) => `${d} ${['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][m - 1]}`,
  between: (a, b) => `${a} to ${b}`,
  adultChild: (a, c) => `adult ${a}, child ${c}`,
  weekdays: ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
  everyWeek: (xs) => `every ${xs.join(', ')}`,
  everyMonth: (n, d) => `the ${['first', 'second', 'third', 'fourth'][n - 1]} ${d} of each month`,
  feast: { '01-01': '1 January', seollal: 'Seollal (Lunar New Year)', chuseok: 'Chuseok' },
  ifHoliday: { next: 'If the closing day is a public holiday, it opens and closes on the next working day instead', open: 'Open if the closing day is a public holiday' },
};

const zh = {
  stops: (p) => `景点${sights(p)}处${meals(p) ? `、用餐${meals(p)}次` : ''}`,
  title: '济州AI旅行助手', reset: '重新开始', language: '语言', apply: '确定', close: '关闭', back: '返回列表',
  list: (xs) => xs.join('、'), comma: '，', gap: '', sentences: (xs) => xs.map((x) => (/[。！？]$/.test(x) ? x : `${x}。`)).join(''),
  won: (n) => (n ? `${comma(n)}韩元` : '免费'), cash: (n) => `${comma(n)}韩元`, wonUnit: '韩元',
  span: (m) => [m >= 60 && `${Math.floor(m / 60)}小时`, (m % 60 || m < 60) && `${m % 60}分钟`].filter(Boolean).join(''), shortSpan: (m) => (m < 60 ? `${m}分` : zh.span(m)), driveMin: (m) => `开车或打车${zh.span(m)}`,
  range: (a, b) => `${a}~${b}`, until: (x) => `到${x}`, to: (x) => `~${x}`, hour: (n) => `${n}点`, clock: '现在', sunsetAt: (x) => `日落${x}`, limitName: '希望结束的时间',
  day: (iso) => { const d = new Date(`${iso}T00:00`); return `${d.getMonth() + 1}月${d.getDate()}日星期${'日一二三四五六'[d.getDay()]}`; }, dayShort: (iso) => { const d = new Date(`${iso}T00:00`); return `${d.getMonth() + 1}月${d.getDate()}日(周${'日一二三四五六'[d.getDay()]})`; }, today: '今天', tomorrow: '明天',
  count: { adults: (n) => `大人${n}位`, children: (n) => `孩子${n}位` }, party: (a, c) => [a && zh.count.adults(a), c && zh.count.children(c)].filter(Boolean).join('、'), people: (n) => `${n}位`,
  island: '全岛', none: '无', unset: '未定', yesno: { true: '是', false: '否' }, without: (x) => `不要${x}`, lastStop: '在最后一站结束',
  rain: (x) => `雨${x}毫米`, wind: (x) => `风${x}米/秒`, temp: (x) => `${x}度`,

  understood: '出行条件', pressToChange: '点击修改', changeAll: '修改条件', guess: '默认', guessed: '（默认）', changedTag: '已改', moreHint: '预算、用餐、步行',
  guessNote: '您没有提到，因此使用了默认值。', applyAgain: '按此重新安排', moreToSet: '更多选项', timeOf: { start: '出发时间', end: '结束时间' },
  field: { day: '日期', time: '时间', now: '现在时间', start: '出发', trip: '出发和到达', start_place: '出发地', end: '结束', finish: '返回地', regions: '区域', away: '不去的区域', people: '和谁', adults: '大人', children: '孩子', weather: '天气', interests: '喜好', avoid: '想避开', budget: '预算', pace: '节奏', more: '更多条件', lunch: '午餐', dinner: '晚餐', food: '想吃', food_at: '每餐想吃', food_avoid: '不能吃', indoor_only: '只去室内', easy_walk: '少走路', thrifty: '节省', ways: '出行方式' },
  meal: { auto: '时间合适就吃', yes: '一定要吃', no: '不吃' },
  regionNote: '不选择时会在全岛查找。', budgetNote: '所有人的门票和餐费合计。',

  board: {
    title: (regions) => `${regions.length ? regions.map((r) => zh.regionTitle[r]).join('和') : '济州'}一日行程`,
    facts: (p, name) => [zh.stops(p), p.totals.travel && `车程${zh.span(p.totals.travel)}`, p.finish.id ? `${hhmm(p.finish.t)}${p.finish.id === p.start.id ? '回到' : '到达'}${name(p.finish.id)}` : `${hhmm(p.finish.t)}结束`].filter(Boolean),
    ok: (n) => `${n}项核对无误`, bad: (n, bad) => `${n}项核对中有${bad}项有问题`,
    making: '正在制作行程', failed: '无法排出行程', empty: '还没有行程', emptyNote: '写下旅行计划或选择条件，这里就会显示一天的行程。',
    weather: (x, said) => (said ? `${x}，按您说的天气安排` : `预报：${x}`), noForecast: '这一天还没有天气预报。',
  },
  step: { read: '理解您的话', search: '查找合适的地方', plan: '安排行程', check: '再次核对', say: '撰写回答' },
  stepNote: { read: () => '和谁、什么时候、去哪里', search: (n) => `从${n}处景点中`, plan: () => '按照开放时间和车程', check: () => '用资料核对时间和费用', say: () => '说明选择的理由' },
  steps: { read: '正在理解您的话', search: '正在查找合适的地方', plan: '正在安排行程', check: '正在再次核对', say: '正在撰写回答' },
  noPlan: { past: '希望结束的时间已经过了。请推迟结束时间或更换日期。', order: '结束时间早于出发时间，请修改其中一个。', none: '在这个条件下没有能去的地方。请放宽时间或区域。', empty: '那时还没有行程。' },

  times: { title: (iso) => `${zh.dayShort(iso)}行程`, later: () => '按第一站的开放时间晚一点出发', back: '返程', onward: '最后一段', late: (x) => `晚${x}`, sunset: (x) => `日落${x}` },
  news: { swap: (a, b) => `用${b}替换了${a}。`, add: (x) => `加上了${x}。`, remove: (x) => `去掉了${x}。`, moved: (n) => `有${n}处的时间变了。`, cost: (x, up, all) => `费用${up ? '增加' : '减少'}${x}，合计${all}。`, arrive: (x, to) => (to ? `${x}到达${to}。` : `${x}结束。`) },
  leave: (x) => `从${x}出发`, arrive: (x) => `到达${x}`, spare: (x) => `空余${x}`, undo: '撤销', isNew: '新加入', moved: (x) => `原为${x}`, longer: (x) => `多停留${x}`, shorter: (x) => `少停留${x}`,
  mealOf: { lunch: '午餐', dinner: '晚餐' }, status: { done: '已去过', now: '您在这里' }, booking: { required: '需要提前预约', recommended: '建议提前预约' },
  fee: { ticket: '门票', meal: '餐费', free: '免费入场', unknown: '价格未确认', line: (label, all, n, each) => `${label}${n > 1 ? `${n}位共` : ''}${all}${each.length ? `（${each.map(([who, x]) => `${who}${x}`).join('，')}）` : ''}` },
  openHours: (a, b, last, shop) => `${a}~${b}${shop ? '营业' : '开放'}${last ? `，${last}停止${shop ? '点餐' : '入场'}` : ''}`, always: '全天开放', daylight: '仅限白天', shut: '目前关闭', lastEntry: (x) => `${x}停止入场`,
  whyLabel: '选择理由', whyText: (codes) => codes.map((c) => (c.startsWith('interest:') ? `符合您的喜好（${zh.interest[c.slice(9)]}）` : zh.why[c])).join('，'),
  why: { asked: '您点名想去', food: '您想吃的菜', kids_food: '适合孩子吃', rain_ok: '下雨也能参观', wind_ok: '刮大风也能参观', before_rain: '下雨前先去户外', easy_walk: '路好走', kids: '适合孩子', near: '离上一站近', popular: '初访济州的热门去处' },
  swap: '更换', remove: '去掉', more: '详情', add: '加上', addAnyway: '仍要加上', addAgain: '重新加上', swapOf: (x) => `更换${x}`, did: { remove: (a) => `去掉${a}`, add: (a) => `加上${a}`, swap: (a, b) => `${a}换成${b}`, undo: '撤销' },
  altsOf: (x) => `可以代替${x}的地方`, altsNote: '换成这些地方，其他安排都不受影响。', noAlts: '这个时段没有其他合适的地方。', choose: '换成这里', keepIt: '保持不变', fromHere: (m) => (m ? `离上一站开车${m}分钟` : '就在上一站旁边'), costDiff: (d, x) => (d ? `比现在${d < 0 ? '少' : '多'}${x}` : '费用与现在相同'),
  totals: { travel: '开车或打车', visit: '停留时间', tickets: '门票', meals: '餐费', cost: '合计' }, totalOf: (who) => `合计（${who}）`, budgetLeft: (x) => `预算还剩${x}。`, budgetOver: (x) => `超出预算${x}。`, costNote: '只包括门票和餐费，不包括打车或用车费用。',
  photoBy: (a, l) => `照片：${a}，${l}`, photoOf: (a) => `照片：${a}`, menuPhoto: '菜品示例',
  driver: { open: '给司机看', copy: '复制地址', copied: '已复制', says: (x) => `上面写着：请带我去${x}。名称下面是韩文地址。` },

  map: '地图', fit: '我的路线', whole: '全岛', zoomIn: '放大', zoomOut: '缩小', goWay: '去程', backWay: '返程', startMark: '出发', endMark: '到达', bothMark: '出发和到达',

  checks: '行程核对', checkNote: '行程排好后，再次与资料核对的结果。', checkLine: (what, state) => `${what}：${state}`, ok: '正确', bad: '有问题', care: '请注意',
  check: { hours: '开放时间', travel: '车程', finish: '结束时间', weather: '天气', cost: '费用', repeat: '重复', walking: '步行' },
  checked1: {
    hours: (p, name) => {
      const first = p.n > 1 ? `${p.n}处都在开放时间内。` : '这一处在开放时间内。', who = p.tight && `${p.n > 1 ? '时间最紧的' : ''}${name(p.tight.id)}`;
      return who ? `${first}${who}${p.tight.room ? `${p.n > 1 ? '也' : ''}还有${zh.span(p.tight.room)}空余。` : '时间刚好，没有空余。'}` : first;
    },
    travel: (p) => (!p.legs ? '没有需要坐车的路段。' : p.legs === 1 ? `只有1段车程，需要${zh.span(p.total)}，已经留出足够的时间。` : `共${p.legs}段车程，合计${zh.span(p.total)}，每段都留出了足够的时间。`),
    finish: (p, name) => (p.room ? `${p.place ? `${hhmm(p.at)}到达${name(p.place)}` : `最后一站${hhmm(p.at)}结束`}，离${hhmm(p.deadline)}还有${zh.span(p.room)}。` : p.place ? `${hhmm(p.at)}准时到达${name(p.place)}。` : `最后一站在${hhmm(p.at)}准时结束。`),
    weather: (p) => (p.wet ? `下雨时去的${p.wet}处，雨天也能参观。` : '没有受天气影响的地方。'),
    cost: (p) => `${zh.party(p.adults, p.children)}的门票和餐费重新相加，仍为${comma(p.total)}韩元。${p.budget == null ? '' : p.budget > p.total ? `预算还剩${comma(p.budget - p.total)}韩元。` : '正好等于预算。'}`,
    repeat: () => '没有重复去同一个地方。',
    walking: () => '没有不好走的地方。',
  },
  asked: { rain: (n) => `${n}会淋雨，但按您的要求安排了。`, steps: (n) => `${n}不好走，但按您的要求安排了。` },
  wrong: { outside: (n) => `${n}那时不开放`, closed: (n) => `${n}当天休息`, travel: (n, b) => `到${n}需要${b.need}分钟，但只有${b.gap}分钟`, finish: (n, b) => `晚${b.over}分钟结束`, rain: (n) => `${n}有雨`, wind: (n) => `${n}有大风`, sum: () => '合计不一致', over: (n, b) => `超出预算${comma(b.over)}韩元`, repeat: (n) => `${n}去了两次`, steps: (n) => `${n}不好走` },
  leftOut: '没有安排的地方',
  whyNot: { closed_now: '这段时间闭馆', closed_weekday: '当天是固定休息日', closed_monthly: '当天是每月休息日', closed_holiday: '节假日闭馆', user: '您要求去掉', hours: '那个时间已关门或停止入场', rain: '户外景点，下雨不便参观', wind: '大风时危险或关闭', dark: '那个时间天已经黑了', indoor_only: '在户外', partly: '有一部分在户外', steps: '不好走', avoid: '属于您想避开的类型', kids: '不适合小孩', budget: '超出预算', time: '时间不够往返', no_room: '时间排不下', less_fit: '先安排了更符合要求的地方', region: '不在您选择的区域内', clash: '与其他安排时间冲突' },

  all: '全部', placeCount: (n) => `${n}处景点`, placeInfo: '景点信息', adultFee: (x) => `成人${x}`, addTo: '加入行程', inPlan: (x) => `${x}已在行程中`,
  setting: { indoor: '室内', outdoor: '户外', mixed: '室内外' }, rainFit: { fine: '下雨也能参观', partial: '只有一部分能避雨', bad: '下雨不便参观' }, stroller: { ok: '可以通行', partial: '仅部分路段', no: '不便通行', unknown: '未确认' }, walking: { easy: '路好走', some: '有少量不好走的路段', hard: '不好走' },
  info: { hours: '开放时间', closed: '休息日', break: '休息时间', stay: '停留时间', area: '区域', address: '地址', phone: '电话', kids: '带孩子', stroller: '婴儿车', walking: '步行', rain: '雨天', notice: '注意事项', menu: '招牌菜', lastOrder: '最后点餐' }, noClosing: '无固定休息日',
  tip: '小贴士', site: '官方网站', origin: '资料来源', checked: (d) => `${d}确认`, help: '路上需要翻译或旅游咨询时，请拨打1330韩国旅游热线，24小时提供中文服务。',

  wx: { forecast: '按预报', clear: '晴', cloudy: '阴', rain: '雨', 'rain-pm': '下午有雨', wind: '大风' }, wxCast: (x) => `${x}（预报）`, wxNone: '暂无预报', weatherNote: '选择天气后，将按所选天气安排，不再使用预报。', weatherCredit: '天气预报',
  meal1: '餐厅', perPerson: '每人', each: (x) => `每人${x}`, minPeople: (n) => `${n}人起点`, askShop: '请咨询餐厅', askDays: (x) => `周${x}可能休息，请先致电`, shopNote: '菜单、价格和营业时间可能变动，出发前请致电确认。',
  retime: (x) => `从现在（${x}）重新安排`, sizeBig: '放大文字', sizeNormal: '恢复文字大小', reload: '重新加载', tooMany: '请求过多，请一分钟后再试。', paceSaid: { relaxed: '轻松行程', packed: '充实行程' },
  about: ['车程为自驾预计时间。', (d) => `开放时间和价格截至${d}，可能变动，出发前请确认。`],
  credits: '照片、地图和字体来源', mapCredit: '地图和道路', fontCredit: '韩文标题使用济州特别自治道的济州黑体，正文使用Noto Sans。', photoNote: '照片会按画面缩小或裁剪；不允许修改的照片不裁剪。美食照片为菜品示例。', noPhotos: '没有照片。',

  talk: { mine: '您写的话', changed: '您修改的内容', answer: '回答', next: '还可以这样说', ph: '想修改或想了解的内容', before: (n) => `之前的${n}条对话` },
  again: '请用中文说', send: '发送', stop: '停止', stopped: '已停止。', failed: '连接已断开，请检查网络后重新发送。', broken: '无法处理该请求。', lost: '之前的行程已过期，请重新告诉我们您的旅行计划。',
  first: { title: '制作济州一日行程', sub: '写下人数、区域、时间、预算和喜好，我们会按照开放时间和车程为您安排。', ph: '例如：想和父母在西归浦慢慢玩到下午6点', go: '制作行程', egs: '试试这些例子', pick: '直接选择条件', sample: '行程示例', sampleOf: (x) => x },

  regionTitle: { 'jeju-si': '济州市', east: '济州东部', south: '西归浦和中文', west: '济州西部' },
  region: { 'jeju-si': '济州市', east: '东部', south: '西归浦和中文旅游区', west: '西部' },
  interest: { kids: '适合孩子', nature: '自然风光', sea: '大海', walk: '散步', hiking: '登山徒步', history: '历史', culture: '文化', art: '艺术', 'media-art': '媒体艺术', science: '科学', animals: '动物', plants: '花草植物', food: '美食', cafe: '茶和咖啡', shopping: '市场购物', photo: '拍照', activity: '动手体验', healing: '安静休息', 'local-life': '当地生活' },
  avoid: { museum: '博物馆和展馆', walk: '需要多走路的地方', outdoor: '户外', sea: '海边', shopping: '市场购物', activity: '体验项目', hiking: '登山徒步' },
  food: { pork: '猪肉', seafood: '海鲜', noodle: '面条', vegetarian: '素食', chicken: '鸡肉', beef: '牛肉' },
  pace: { relaxed: '轻松', normal: '普通', packed: '充实' },
  mealSaid: { lunch: { yes: '要吃午餐', no: '不吃午餐' }, dinner: { yes: '要吃晚餐', no: '不吃晚餐' } },
  category: { museum: '博物馆', coast: '海岸', garden: '花园', gallery: '美术馆', beach: '海滩', 'media-art': '媒体艺术', forest: '森林', waterfall: '瀑布', market: '市场', oreum: '火山丘', park: '公园', 'theme-park': '主题乐园', heritage: '古迹', aquarium: '水族馆', island: '岛屿', cave: '洞窟', village: '民俗村' },
  kids: ['不适合', '适合大一点的孩子', '适合带孩子', '孩子特别喜欢'],
  season: (a, b) => zh.between(zh.monthDay(...a), zh.monthDay(...b)),
  monthDay: (m, d) => `${m}月${d}日`,
  between: (a, b) => `${a}至${b}`,
  adultChild: (a, c) => `成人${a}，儿童${c}`,
  weekdays: ['一', '二', '三', '四', '五', '六', '日'],
  everyWeek: (xs) => `每周${xs.join('、')}`,
  everyMonth: (n, d) => `每月第${'一二三四'[n - 1]}个星期${d}`,
  feast: { '01-01': '1月1日', seollal: '春节', chuseok: '中秋节' },
  ifHoliday: { next: '休息日遇公共假日则照常开放，顺延至下一个工作日休息', open: '休息日遇公共假日则照常开放' },
};

export const TEXT = { ko, en, zh };
