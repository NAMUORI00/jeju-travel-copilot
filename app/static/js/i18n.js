/** 화면 글(한국어, 영어, 중국어). 숫자나 이름이 들어가는 글은 함수로 둔다. */
import { hhmm, josa } from './util.js';

export const LANGS = { ko: '한국어', en: 'English', zh: '中文' };

const comma = (n) => n.toLocaleString('en-US');
const meals = (p) => p.stops.filter((s) => s.kind === 'meal').length, sights = (p) => p.stops.length - meals(p);
const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

const ko = {
  title: '제주 맞춤형 AI 여행 비서', reset: '새로 만들기', sureReset: '지금 일정을 지우고 처음부터 다시 만들까요?', keepPlan: '그대로 두기', language: '언어', close: '닫기',
  list: (xs) => xs.join(', '), comma: ', ', gap: ' ', sentences: (xs) => xs.map((x) => (/[.!?]$/.test(x) ? x : `${x}.`)).join(' '),
  won: (n) => (n ? `${comma(n)}원` : '무료'), cash: (n) => `${comma(n)}원`, wonUnit: '원',
  span: (m) => [m >= 60 && `${Math.floor(m / 60)}시간`, (m % 60 || m < 60) && `${m % 60}분`].filter(Boolean).join(' '), driveMin: (m) => `차로 ${ko.span(m)}`,
  range: (a, b) => `${a}~${b}`, hour: (n) => `${n}시`,
  day: (iso) => { const d = new Date(`${iso}T00:00`); return `${d.getMonth() + 1}월 ${d.getDate()}일 ${'일월화수목금토'[d.getDay()]}요일`; }, dayShort: (iso) => { const d = new Date(`${iso}T00:00`); return `${d.getMonth() + 1}월 ${d.getDate()}일(${'일월화수목금토'[d.getDay()]})`; }, today: '오늘', tomorrow: '내일',
  count: { adults: (n) => `어른 ${n}명`, children: (n) => `아이 ${n}명` }, party: (a, c) => [a && ko.count.adults(a), c && ko.count.children(c)].filter(Boolean).join(', '), people: (n) => `${n}명`,
  island: '제주 전체', none: '없음', unset: '미정', yesno: { true: '예', false: '아니요' }, without: (x) => `${x} 제외`, lastStop: '마지막 장소에서 종료',
  rain: (x) => `비 ${x}mm`, wind: (x) => `바람 ${x}m/s`, temp: (x) => `${x}도`,

  // 조건
  understoodDay: '일정 안에서 이동', tab: { route: '일정', cost: '비용' }, seeAnswer: '답 보기', km: (x) => `${x}km`, changeBudget: '예산 바꾸기', understood: '여행 조건', changeAll: '조건 변경', guess: '기본값', guessed: '(기본값)',
  guessNote: '입력하신 내용에 없어 기본값을 넣었습니다.', applyAgain: '이 조건으로 다시 만들기', moreToSet: '상세 조건', timeOf: { start: '출발 시각', end: '종료 시각' },
  field: { day: '날짜', time: '시간', now: '현재 시각', start: '출발', trip: '출발과 도착', start_place: '출발지', end: '종료', finish: '도착지', regions: '지역', away: '제외할 지역', people: '인원', adults: '어른', children: '아이', weather: '날씨', interests: '취향', avoid: '제외할 곳', budget: '예산', pace: '일정 속도', more: '상세 조건', lunch: '점심', dinner: '저녁', food: '원하는 메뉴', food_at: '끼니별 메뉴', food_avoid: '못 먹는 음식', indoor_only: '실내만', easy_walk: '많이 걷지 않기', thrifty: '비용 아끼기', ways: '기타 조건' },
  meal: { auto: '시간이 맞으면 포함', yes: '포함', no: '제외' },
  regionNote: '선택하지 않으면 제주 전체에서 찾습니다.', budgetNote: '전체 인원의 입장료와 식비를 합한 금액입니다.',

  // 짜는 동안과 짜지 못한 때
  steps: { read: '말씀을 읽고 있습니다', search: '갈 만한 곳을 찾고 있습니다', plan: '일정을 짜고 있습니다', check: '운영시간과 비용을 다시 맞춰 보고 있습니다', say: '설명을 쓰고 있습니다' },
  noPlan: { past: '종료 시각이 이미 지났습니다', order: '종료 시각이 출발 시각보다 빠릅니다', none: '이 조건으로 갈 수 있는 곳이 없습니다', },

  // 들르는 곳
  leave: (x) => `${x} 출발`, startAt: (x) => `${x} 출발`, arrive: (x) => `${x} 도착`, spare: (x) => `${x} 여유`, undo: '되돌리기', isNew: '추가됨', moved: (x) => `원래 ${x}`, longer: (x) => `${x} 늘어남`, shorter: (x) => `${x} 줄어듦`,
  mealOf: { lunch: '점심', dinner: '저녁' }, status: { done: '방문 완료', now: '지금 여기' }, booking: { required: '사전 예약 필수', recommended: '사전 예약 권장' },
  fee: { ticket: '입장료', meal: '식비', free: '입장 무료', unknown: '요금 확인 필요', line: (label, all, n, each) => `${label} ${n > 1 ? `${n}명 ` : ''}${all}${each.length ? ` (${each.map(([who, x]) => `${who} ${x}`).join(', ')})` : ''}` },
  openHours: (a, b, last, shop) => `${shop ? '영업' : '운영'} ${a}~${b}${last ? `, ${shop ? '주문' : '입장'} 마감 ${last}` : ''}`, always: '상시 개방', daylight: '일출부터 일몰까지', shut: '휴관 중', lastEntry: (x) => `입장 마감 ${x}`,
  swap: '다른 곳으로 바꾸기', remove: '빼기', more: '자세히', add: '일정에 넣기', addAnyway: '그래도 넣기', addAgain: '다시 넣기', did: { remove: (a) => `${a} 빼기`, add: (a) => `${a} 넣기`, swap: (a, b) => `${a}${josa(a, '을', '를')} ${b}${josa(b, '으로', '로')} 변경`, undo: '되돌리기' },
  altsOf: (x) => `${x} 대신 갈 만한 곳`, altsNote: '다른 일정은 그대로 두고 바꿀 수 있는 곳입니다.', choose: '이곳으로 바꾸기', keepIt: '그대로 두기', noAlts: '이 시간에 바꿀 만한 다른 곳이 없습니다.', waiting: '설명이 끝나는 대로 이어서 고칩니다.', fromHere: (m) => (m ? `앞 장소에서 차로 ${m}분` : '앞 장소 바로 옆'), costDiff: (d, x) => (d ? `${x} ${d < 0 ? '덜' : '더'} 듭니다` : '비용은 같습니다'),
  budgetFit: '예산에 딱 맞습니다.', budgetLeft: (x) => `예산에서 ${x} 남습니다.`, budgetOver: (x) => `예산을 ${x} 초과합니다.`,
  photoBy: (a, l) => `사진 ${a}, ${l}`, photoOf: (a) => `사진 ${a}`, menuPhoto: '메뉴 예시',
  driver: { open: '기사에게 보여 주기', copy: '주소 복사', copied: '복사했습니다', says: () => '' },

  // 지도
  map: '지도', fit: '내 일정', whole: '제주 전체', zoomIn: '확대', zoomOut: '축소', startMark: '출발', endMark: '도착', bothMark: '출발과 도착',

  // 점검
  checks: '일정 확인 결과', checkNote: '운영시간과 이동시간, 비용을 자료와 한 번 더 맞춰 보았습니다.', checkLine: (what, state) => `${what} ${state}`, ok: '이상 없음', bad: '확인 필요', care: '참고',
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
  whyNot: { closed_now: '휴관 기간', closed_weekday: '정기 휴무일', closed_monthly: '이달 휴무일', closed_holiday: '명절, 공휴일 휴무', user: '직접 제외한 곳', hours: '운영시간 또는 입장 마감 이후', rain: '비가 와서 제외한 야외 관광지', wind: '강풍으로 제외', dark: '일몰 이후', indoor_only: '야외 관광지', partly: '일부 야외인 관광지', steps: '걷기 힘든 곳', avoid: '제외를 요청한 유형', kids: '어린아이와 가기 어려움', budget: '예산 초과', time: '이동과 관람 시간 부족', no_room: '남은 시간 부족', less_fit: '다른 관광지가 조건에 더 맞음', region: '선택한 지역 밖', clash: '다른 일정과 시간 겹침' },

  // 관광지 자료
  all: '전체', placeCount: (n) => `관광지 ${n}곳`, placeInfo: '상세 정보', addTo: '일정에 추가', inPlan: (x) => `${x} 방문 예정`,
  setting: { indoor: '실내', outdoor: '야외', mixed: '실내와 야외' }, rainFit: { fine: '관람 가능', partial: '일부 구간만 관람 가능', bad: '관람하기 어려움' }, stroller: { ok: '이용 가능', partial: '일부 구간만 가능', no: '이용하기 어려움', unknown: '확인 필요' }, walking: { easy: '걷기 편함', some: '걷기 힘든 구간이 조금 있음', hard: '걷기 힘든 곳' },
  info: { hours: '운영시간', closed: '휴무일', break: '브레이크 타임', stay: '소요시간', address: '주소', phone: '전화', kids: '아이 동반', stroller: '유모차', walking: '보행', rain: '비 오는 날', notice: '유의사항', menu: '대표 메뉴', lastOrder: '마지막 주문' }, noClosing: '연중무휴',
  tip: '방문 팁', site: '공식 홈페이지', origin: '출처', checked: (d) => `${d} 확인`, help: '여행 안내가 필요하면 관광통역안내전화 1330으로 문의하세요. 24시간 운영합니다.',

  wx: { forecast: '예보대로', clear: '맑음', cloudy: '흐림', rain: '비', 'rain-pm': '오후부터 비', wind: '강풍' }, wxCast: (x) => `${x}, 예보`, wxNone: '예보 없음', weatherNote: '날씨를 고르면 예보 대신 그 날씨로 짭니다.', weatherCredit: '날씨 예보',
  meal1: '음식점', perPerson: '1인', each: (x) => `1인 ${x}`, minPeople: (n) => `${n}인부터 주문`, askShop: '가게에 문의', askDays: (x) => `${x}요일은 쉴 수 있어 전화 확인`, shopNote: '메뉴와 가격, 영업시간은 가게 사정으로 바뀔 수 있으니 방문 전에 전화로 확인하세요.',
  retime: (x) => `지금(${x})부터 다시 짜기`, sizeBig: '글자 크게', sizeNormal: '글자 보통', reload: '다시 불러오기', tooMany: '요청이 많아 잠시 쉬어 갑니다. 1분 뒤에 다시 보내 주세요.', paceSaid: { relaxed: '여유로운 일정', packed: '알찬 일정' },
  about: ['이동시간은 자동차 기준 예상 시간입니다.', (d) => `운영시간과 요금은 ${d} 기준이며 바뀔 수 있으니 방문 전에 확인하세요.`],
  credits: '사진, 지도, 글꼴 출처', mapCredit: '지도와 도로', fontCredit: '글꼴은 네이버의 나눔고딕, 제주특별자치도의 제주고딕, Noto Sans입니다.', photoNote: '사진은 화면 크기에 맞게 줄이거나 잘라 표시합니다. 변경 금지 조건의 사진은 자르지 않습니다. 음식 사진은 메뉴 예시입니다.',

  // 대화와 첫 화면
  talk: { next: '이어서 말해 보세요', ph: '바꿀 점이나 궁금한 점', before: (n) => `지난 대화 ${n}개`, title: '지금까지 나눈 말' },
  again: '한국어로 말해 줘', send: '보내기', stop: '멈춤', stopped: '답변을 멈췄습니다.', failed: '연결이 끊겼습니다. 인터넷 연결을 확인한 뒤 다시 보내 주세요.', broken: '처리할 수 없는 요청입니다.', lost: '이전 일정이 만료되었습니다. 여행 조건을 다시 입력해 주세요.',
  first: { title: '제주 하루 여행 일정을 짜 드립니다', sub: '누구와 어디를 몇 시까지 다닐지 적어 주세요. 여러 날이면 하루씩 짤 수 있습니다.', ph: '예: 부모님과 서귀포를 저녁 6시까지 천천히', go: '일정 짜기', egs: '이렇게 말해 보세요', pick: '조건을 골라서 짜기', today: (x) => `오늘 제주는 ${x}`, anyDay: '오늘 어디로 갈까요', degrees: (x) => `낮 기온은 ${x}입니다.`, fine: (n) => `비가 와도 볼 수 있는 곳이 ${n}곳 있습니다.`, seeFine: '비 오는 날 갈 만한 곳 보기' },

  // 낱말
  regionTitle: { 'jeju-si': '제주시', east: '제주 동부', south: '서귀포와 중문', west: '제주 서부' },
  region: { 'jeju-si': '제주시', east: '동부', south: '서귀포와 중문', west: '서부' },
  interest: { kids: '아이와 가기 좋은 곳', nature: '자연 풍경', sea: '바다', walk: '산책', hiking: '오름과 등산', history: '역사', culture: '문화', art: '미술', 'media-art': '미디어아트', science: '과학', animals: '동물', plants: '꽃과 식물', food: '먹거리', cafe: '차와 카페', shopping: '시장과 쇼핑', photo: '사진', activity: '체험과 액티비티', healing: '조용한 휴식', 'local-life': '현지 분위기' },
  avoid: { museum: '박물관과 전시관', walk: '많이 걷는 곳', outdoor: '야외', sea: '바다', shopping: '시장과 쇼핑', activity: '체험과 액티비티', hiking: '오름과 등산' },
  food: { pork: '돼지고기', seafood: '해산물', noodle: '국수', vegetarian: '채식', chicken: '닭고기', beef: '소고기' },
  pace: { relaxed: '여유롭게', normal: '보통', packed: '알차게' },
  mealSaid: { lunch: { yes: '점심 꼭', no: '점심 빼기' }, dinner: { yes: '저녁 꼭', no: '저녁 빼기' } },
  category: { museum: '박물관', coast: '해안', garden: '정원', gallery: '미술관', beach: '해수욕장', 'media-art': '미디어아트', forest: '숲', waterfall: '폭포', market: '시장', oreum: '오름', park: '공원', 'theme-park': '테마파크', heritage: '유적', aquarium: '수족관', island: '섬', cave: '동굴', village: '민속마을' },
  kids: ['맞지 않음', '큰 아이라면 괜찮음', '아이와 가기 좋음', '아이가 특히 좋아함'],
  season: (a, b) => ko.between(ko.monthDay(...a), ko.monthDay(...b)),
  monthDay: (m, d) => `${m}월 ${d}일`,
  between: (a, b) => `${a}부터 ${b}까지`,
  adultChild: (a, c) => `어른 ${a}, 아이 ${c}`,
  weekdays: ['월', '화', '수', '목', '금', '토', '일'],
  everyWeek: (xs) => `매주 ${xs.join(', ')}요일`,
  everyMonth: (n, d) => `매월 ${['첫째', '둘째', '셋째', '넷째'][n - 1]} ${d}요일`,
  feast: { '01-01': '1월 1일', seollal: '설날', chuseok: '추석' },
  ifHoliday: { next: '쉬는 요일이 공휴일이면 문을 열고 그다음 평일에 쉼', open: '쉬는 요일이 공휴일이면 문을 엶' },

  // 하루 일정
  menu: '메뉴', dayTitle: (iso, regions) => `${ko.dayShort(iso)} ${regions.length ? ko.list(regions.map((r) => ko.regionTitle[r])) : '제주'}`, finish: '종료', dayEnd: '일정 끝', saysRain: (x) => /비/.test(x), wxAt: (x, rough) => (rough ? `이때 날씨는 ${x}` : `이때 기온은 ${x}`),
  left: (x, m) => `${x}까지 ${m} 여유`, exact: (x) => `${x}에 딱 맞춰 끝납니다`, late: (x, m) => `${x}보다 ${m} 늦음`, sum: (x) => `총 ${x}`, sunset: (x) => `해는 ${x}에 집니다.`,
  leaveLater: '첫 장소가 여는 시각에 맞춰 조금 늦게 나섭니다.', nextDoor: '바로 옆',
  stay: (x, m) => `${x}까지 ${m}`, insteadOf: (x) => `${x} 대신`, eat: (k, menu, kids) => `${ko.mealOf[k]}은 ${menu}입니다.${kids ? ' 아이도 먹기 좋습니다.' : ''}`,
  inRain: { fine: '비가 와도 볼 수 있습니다.', partial: '비가 오면 일부만 볼 수 있습니다.', bad: '비가 오면 보기 어렵습니다.' }, ifRain: (x) => `비가 오면 ${x} 어떠세요?`,
  swapMeal: '다른 음식점으로 바꾸기', elsePlace: '마음에 드는 곳이 없으면 맨 위 검색창에 "바다가 보이는 곳으로 바꿔 줘"처럼 적어 주세요.', elseMeal: '마음에 드는 곳이 없으면 맨 위 검색창에 "점심은 국수로 바꿔 줘"처럼 적어 주세요.',
  longerDay: '한 시간 더 놀기', shorterDay: '한 시간 일찍 끝내기', costOf: (who) => `${who}의 입장료와 식비입니다. 교통비는 뺐습니다.`, moves: (m, km) => `이동은 차로 ${m}, ${km}km입니다.`, setBudget: '예산 정하기',
  undoLast: '방금 바꾼 것 되돌리기', diff: { cost: '총비용', arrive: '도착', finish: '종료' }, rainedOut: (x) => `${x}(비)`,
  missed: { rain: (n) => `비가 와서 뺀 곳 ${n}곳`, opened: (n) => `이제 갈 수 있는 곳 ${n}곳`, other: (n) => `이번에 넣지 못한 곳 ${n}곳`, tab: { rain: (n) => `비로 뺀 곳 ${n}`, opened: (n) => `갈 수 있는 곳 ${n}`, other: (n) => `못 넣은 곳 ${n}` } }, rainStopped: '맑은 날씨로 다시 짜기', openNow: '비가 오지 않아 갈 수 있습니다',
  sky: { title: '시간별 날씨', none: '아직 예보가 없는 날입니다', dry: '비 없음', said: '직접 정하신 날씨를 기준으로 짰습니다. 기온은 예보입니다.', change: '날씨 직접 고르기' },
  gallery: { title: (n) => `제주에서 갈 만한 곳 ${n}곳`, rain: '비 오는 날 갈 만한 곳', choose: '골라 보기' },
  roundTrip: (x) => `${x}에서 출발해 ${x}${josa(x, '으로', '로')}`, fromTo: (a, b) => `${a}에서 ${b}${josa(b, '으로', '로')}`, pickInterests: '취향 고르기', pickMore: '식사, 걷기 등 상세 조건', guessKey: '흐린 글자는 입력하지 않아 기본값으로 정한 조건입니다.',
};

const en = {
  title: 'Jeju AI Travel Copilot', reset: 'Start over', sureReset: 'Clear this itinerary and start again?', keepPlan: 'Keep it', language: 'Language', close: 'Close',
  list: (xs) => xs.join(', '), comma: ', ', gap: ' ', sentences: (xs) => xs.map((x) => (/[.!?]$/.test(x) ? x : `${x}.`)).join(' '),
  won: (n) => (n ? `₩${comma(n)}` : 'free'), cash: (n) => `₩${comma(n)}`, wonUnit: 'won',
  span: (m) => [m >= 60 && `${Math.floor(m / 60)} h`, (m % 60 || m < 60) && `${m % 60} min`].filter(Boolean).join(' '), driveMin: (m) => `${en.span(m)} by car or taxi`,
  range: (a, b) => `${a} to ${b}`, hour: (n) => `${n}:00`,
  day: (iso) => new Date(`${iso}T00:00`).toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' }), dayShort: (iso) => new Date(`${iso}T00:00`).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' }), today: 'Today', tomorrow: 'Tomorrow',
  count: { adults: (n) => plural(n, 'adult'), children: (n) => plural(n, 'child', 'children') }, party: (a, c) => [a && en.count.adults(a), c && en.count.children(c)].filter(Boolean).join(', '), people: (n) => `${n}`,
  island: 'the whole island', none: 'none', unset: 'not set', yesno: { true: 'yes', false: 'no' }, without: (x) => `no ${x}`, lastStop: 'the last stop',
  rain: (x) => `rain ${x} mm`, wind: (x) => `wind ${x} m/s`, temp: (x) => `${x}°C`,

  understoodDay: 'Jump to', tab: { route: 'Itinerary', cost: 'Cost' }, seeAnswer: 'See the answer', km: (x) => `${x} km`, changeBudget: 'Change the budget', understood: 'Trip details', changeAll: 'Edit trip details', guess: 'default', guessed: ' (default)',
  guessNote: 'You did not mention this, so we used a default.', applyAgain: 'Make the itinerary again', moreToSet: 'More choices', timeOf: { start: 'Leave at', end: 'Finish by' },
  field: { day: 'Date', time: 'Time', now: 'Time now', start: 'Start', trip: 'Start and end', start_place: 'Start from', end: 'Finish', finish: 'End at', regions: 'Area', away: 'Areas to skip', people: 'Who', adults: 'Adults', children: 'Children', weather: 'Weather', interests: 'You like', avoid: 'You want to avoid', budget: 'Budget', pace: 'Pace', more: 'More details', lunch: 'Lunch', dinner: 'Dinner', food: 'Food you want', food_at: 'Food for each meal', food_avoid: 'Food you cannot eat', indoor_only: 'Indoors only', easy_walk: 'Little walking', thrifty: 'Low cost', ways: 'Other wishes' },
  meal: { auto: 'If it fits', yes: 'Yes', no: 'No' },
  regionNote: 'If you choose nothing, we look all over the island.', budgetNote: 'Tickets and meals for everyone together.',
  steps: { read: 'Reading your message', search: 'Finding places', plan: 'Making the itinerary', check: 'Checking it again', say: 'Writing the answer' },
  noPlan: { past: 'The finishing time has already passed', order: 'The finishing time is before the starting time', none: 'No place fits these details', },
  leave: (x) => `Leave ${x}`, startAt: (x) => `from ${x}`, arrive: (x) => `Arrive at ${x}`, spare: (x) => `${x} to spare`, undo: 'Undo', isNew: 'new', moved: (x) => `was ${x}`, longer: (x) => `${x} longer`, shorter: (x) => `${x} shorter`,
  mealOf: { lunch: 'Lunch', dinner: 'Dinner' }, status: { done: 'visited', now: 'you are here' }, booking: { required: 'You must book ahead', recommended: 'It is better to book ahead' },
  fee: { ticket: 'Tickets', meal: 'Meals', free: 'Free entry', unknown: 'Price not confirmed', line: (label, all, n, each) => `${label} ${all}${n > 1 ? ` for ${n}` : ''}${each.length ? ` (${each.map(([who, x]) => who === en.perPerson ? `${x} each` : `${who === 'Adults' ? 'adult' : 'child'} ${x}`).join(', ')})` : ''}` },
  openHours: (a, b, last, shop) => `Open ${a} to ${b}${last ? `, last ${shop ? 'order' : 'entry'} ${last}` : ''}`, always: 'Always open', daylight: 'Daylight hours only', shut: 'Closed at the moment', lastEntry: (x) => `last entry ${x}`,
  swap: 'Swap for another place', remove: 'Remove', more: 'Details', add: 'Add', addAnyway: 'Add anyway', addAgain: 'Add again', did: { remove: (a) => `Remove ${a}`, add: (a) => `Add ${a}`, swap: (a, b) => `${b} instead of ${a}`, undo: 'Undo' },
  altsOf: (x) => `Instead of ${x}`, altsNote: 'These places fit without breaking the rest of the itinerary.', choose: 'Choose this', keepIt: 'Keep it as it is', noAlts: 'No other place fits this time.', waiting: 'We will make this change as soon as the answer is finished.', fromHere: (m) => (m ? `${m} min by car from the last stop` : 'next to the last stop'), costDiff: (d, x) => (d ? `${x} ${d < 0 ? 'less' : 'more'} than now` : 'Costs the same as now'),
  budgetFit: 'This is exactly your budget.', budgetLeft: (x) => `${x} of your budget is left.`, budgetOver: (x) => `This is ${x} over your budget.`,
  photoBy: (a, l) => `Photo: ${a}, ${l}`, photoOf: (a) => `Photo: ${a}`, menuPhoto: 'example of the dish',
  driver: { open: 'Show to driver', copy: 'Copy the address', copied: 'Copied', says: (x) => `This says: Please take me to ${x}. The Korean address is below the name.` },

  map: 'Map', fit: 'My route', whole: 'Whole island', zoomIn: 'Zoom in', zoomOut: 'Zoom out', startMark: 'start', endMark: 'end', bothMark: 'start and end',

  checks: 'Itinerary check', checkNote: 'We checked opening hours, travel times and costs against our data once more.', checkLine: (what, state) => `${what}: ${state}`, ok: 'OK', bad: 'problem', care: 'please note',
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
  whyNot: { closed_now: 'Closed during that period', closed_weekday: 'Closed on that day of the week', closed_monthly: 'Closed on that day of the month', closed_holiday: 'Closed for the holiday', user: 'You asked to leave it out', hours: 'Closed or past last entry by then', rain: 'Outdoors, hard to enjoy in the rain', wind: 'Unsafe or shut in strong wind', dark: 'It is dark by then', indoor_only: 'Outdoors', partly: 'Partly outdoors', steps: 'Hard to walk around', avoid: 'A kind of place you want to avoid', kids: 'Not suitable for small children', budget: 'Over the budget', time: 'Not enough time to get there and back', no_room: 'No time left for it', less_fit: 'Other places fit your trip better', region: 'Outside the area you chose', clash: 'At the same time as another stop' },

  all: 'All', placeCount: (n) => `${n} places`, placeInfo: 'Place details', addTo: 'Add to my itinerary', inPlan: (x) => `In your itinerary at ${x}`,
  setting: { indoor: 'indoors', outdoor: 'outdoors', mixed: 'indoors and outdoors' }, rainFit: { fine: 'Fine in the rain', partial: 'Only partly sheltered from the rain', bad: 'Hard to enjoy in the rain' }, stroller: { ok: 'Yes', partial: 'Some parts only', no: 'Difficult', unknown: 'Not confirmed' }, walking: { easy: 'Easy to walk around', some: 'A few harder stretches', hard: 'Hard to walk around' },
  info: { hours: 'Opening hours', closed: 'Closing days', break: 'Break', stay: 'Usual stay', address: 'Address', phone: 'Phone', kids: 'With children', stroller: 'Stroller', walking: 'Walking', rain: 'In the rain', notice: 'Good to know', menu: 'Main dish', lastOrder: 'Last order' }, noClosing: 'No regular closing day',
  tip: 'Tip', site: 'Official site', origin: 'Source', checked: (d) => `checked ${d}`, help: 'Need help on the road? Call 1330, the Korea travel hotline, 24 hours a day in English.',

  wx: { forecast: 'Use the forecast', clear: 'Clear', cloudy: 'Cloudy', rain: 'Rain', 'rain-pm': 'Rain in the afternoon', wind: 'Strong wind' }, wxCast: (x) => `${x} (forecast)`, wxNone: 'No forecast yet', weatherNote: 'Choose a weather to use it instead of the forecast.', weatherCredit: 'Weather forecast',
  meal1: 'Restaurant', perPerson: 'per person', each: (x) => `${x} per person`, minPeople: (n) => `orders for ${n} or more`, askShop: 'Ask the restaurant', askDays: (x) => `May be closed on ${x}, so call first`, shopNote: 'Menus, prices and hours can change. Please call before you go.',
  retime: (x) => `Replan from now (${x})`, sizeBig: 'Larger text', sizeNormal: 'Normal text', reload: 'Load again', tooMany: 'Too many requests. Please try again in a minute.', paceSaid: { relaxed: 'relaxed pace', packed: 'full day' },
  about: ['Travel times are estimates for driving.', (d) => `Opening hours and prices were checked on ${d} and can change. Please check before you go.`],
  credits: 'Photo, map and font credits', mapCredit: 'Map and roads', fontCredit: 'Fonts: Nanum Gothic by NAVER, Jeju Gothic by Jeju Special Self-Governing Province, and Noto Sans.', photoNote: 'Photos are resized or cropped to fit the screen. Photos whose licence does not allow changes are not cropped. Food photos are examples of the dish.',

  talk: { next: 'You can also say', ph: 'Change or ask anything', before: (n) => (n === 1 ? '1 earlier message' : `${n} earlier messages`), title: 'Our conversation' },
  again: 'Please say that in English', send: 'Send', stop: 'Stop', stopped: 'Stopped.', failed: 'The connection was lost. Check your internet connection and send it again.', broken: 'We cannot handle that request.', lost: 'This itinerary has expired. Please tell us about your trip again.',
  first: { title: 'Plan one day in Jeju', sub: 'Tell us who is going, where, and until what time. For a longer trip, plan one day at a time.', ph: 'e.g. A slow day in Seogwipo with my parents until 6 pm', go: 'Plan my day', egs: 'Try saying it like this', pick: 'Or choose the details', today: (x) => `Jeju today: ${x.toLowerCase()}`, anyDay: 'Where to today?', degrees: (x) => `${x} during the day.`, fine: (n) => `${n} places are good even in the rain.`, seeFine: 'See places for a rainy day' },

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

  menu: 'Menu', dayTitle: (iso, regions) => `${en.dayShort(iso)}, ${regions.length ? en.list(regions.map((r) => en.regionTitle[r])) : 'Jeju'}`, finish: 'Finish', dayEnd: 'End of the day', saysRain: (x) => /rain/i.test(x), wxAt: (x, rough) => `${rough ? 'Weather' : 'Temperature'} then: ${x}`,
  left: (x, m) => `${m} to spare before ${x}`, exact: (x) => `Ends exactly at ${x}`, late: (x, m) => `${m} later than ${x}`, sum: (x) => `${x} in total`, sunset: (x) => `The sun sets at ${x}.`,
  leaveLater: 'A later start, to match when the first place opens.', nextDoor: 'Right next door',
  stay: (x, m) => `until ${x}, ${m}`, insteadOf: (x) => `Instead of ${x}`, eat: (k, menu, kids) => `${en.mealOf[k]} is ${menu}.${kids ? ' Easy for children to eat, too.' : ''}`,
  inRain: { fine: 'You can enjoy it even in the rain.', partial: 'Only part of it is open to you in the rain.', bad: 'It is hard to enjoy in the rain.' }, ifRain: (x) => `If it rains, go to ${x}`,
  swapMeal: 'Change the restaurant', elsePlace: 'Nothing you like? Type in the search box above, for example "somewhere with a sea view instead".', elseMeal: 'Nothing you like? Type in the search box above, for example "noodles for lunch instead".',
  longerDay: 'Stay out an hour longer', shorterDay: 'Finish an hour earlier', costOf: (who) => `Tickets and meals for ${who}. Transport is not included.`, moves: (m, km) => `${m} on the road, ${km} km.`, setBudget: 'Set a budget',
  undoLast: 'Undo the last change', diff: { cost: 'Total', arrive: 'Arrive', finish: 'Finish' }, rainedOut: (x) => `${x} (rain)`,
  missed: { rain: (n) => `${plural(n, 'place')} left out because of rain`, opened: (n) => `${plural(n, 'place')} you can visit now`, other: (n) => `${plural(n, 'place')} that did not fit`, tab: { rain: (n) => `Rained out ${n}`, opened: (n) => `Can visit now ${n}`, other: (n) => `Left out ${n}` } }, rainStopped: 'Replan for clear weather', openNow: 'Possible now that it is not raining',
  sky: { title: 'Weather by the hour', none: 'No forecast for this day yet', dry: 'no rain', said: 'Based on the weather you set. Temperatures are from the forecast.', change: 'Choose the weather' },
  gallery: { title: (n) => `${plural(n, 'place')} to visit in Jeju`, rain: 'Good in the rain', choose: 'Filter places' },
  roundTrip: (x) => `from ${x} and back`, fromTo: (a, b) => `from ${a} to ${b}`, pickInterests: 'Choose what you like', pickMore: 'Meals, walking and more', guessKey: 'Lighter ones are defaults, because you did not mention them.',
};

const zh = {
  title: '济州AI旅行助手', reset: '重新开始', sureReset: '要清除现在的行程，重新开始吗？', keepPlan: '保留', language: '语言', close: '关闭',
  list: (xs) => xs.join('、'), comma: '，', gap: '', sentences: (xs) => xs.map((x) => (/[。！？]$/.test(x) ? x : `${x}。`)).join(''),
  won: (n) => (n ? `${comma(n)}韩元` : '免费'), cash: (n) => `${comma(n)}韩元`, wonUnit: '韩元',
  span: (m) => [m >= 60 && `${Math.floor(m / 60)}小时`, (m % 60 || m < 60) && `${m % 60}分钟`].filter(Boolean).join(''), driveMin: (m) => `开车或打车${zh.span(m)}`,
  range: (a, b) => `${a}~${b}`, hour: (n) => `${n}点`,
  day: (iso) => { const d = new Date(`${iso}T00:00`); return `${d.getMonth() + 1}月${d.getDate()}日星期${'日一二三四五六'[d.getDay()]}`; }, dayShort: (iso) => { const d = new Date(`${iso}T00:00`); return `${d.getMonth() + 1}月${d.getDate()}日(周${'日一二三四五六'[d.getDay()]})`; }, today: '今天', tomorrow: '明天',
  count: { adults: (n) => `成人${n}位`, children: (n) => `儿童${n}位` }, party: (a, c) => [a && zh.count.adults(a), c && zh.count.children(c)].filter(Boolean).join('、'), people: (n) => `${n}位`,
  island: '全岛', none: '无', unset: '未定', yesno: { true: '是', false: '否' }, without: (x) => `不要${x}`, lastStop: '在最后一站结束',
  rain: (x) => `雨${x}毫米`, wind: (x) => `风${x}米/秒`, temp: (x) => `${x}度`,

  understoodDay: '跳转到', tab: { route: '行程', cost: '费用' }, seeAnswer: '查看回答', km: (x) => `${x}公里`, changeBudget: '修改预算', understood: '出行条件', changeAll: '修改条件', guess: '默认', guessed: '（默认）',
  guessNote: '您没有提到，因此使用了默认值。', applyAgain: '按此重新安排', moreToSet: '更多选项', timeOf: { start: '出发时间', end: '结束时间' },
  field: { day: '日期', time: '时间', now: '现在时间', start: '出发', trip: '出发和到达', start_place: '出发地', end: '结束', finish: '返回地', regions: '区域', away: '不去的区域', people: '和谁', adults: '成人', children: '儿童', weather: '天气', interests: '喜好', avoid: '想避开', budget: '预算', pace: '节奏', more: '更多条件', lunch: '午餐', dinner: '晚餐', food: '想吃', food_at: '每餐想吃', food_avoid: '不能吃', indoor_only: '只去室内', easy_walk: '少走路', thrifty: '节省', ways: '其他要求' },
  meal: { auto: '时间合适就吃', yes: '一定要吃', no: '不吃' },
  regionNote: '不选择时会在全岛查找。', budgetNote: '所有人的门票和餐费合计。',
  steps: { read: '正在理解您的话', search: '正在查找合适的地方', plan: '正在安排行程', check: '正在再次核对', say: '正在撰写回答' },
  noPlan: { past: '希望结束的时间已经过了', order: '结束时间早于出发时间', none: '在这个条件下没有能去的地方', },
  leave: (x) => `从${x}出发`, startAt: (x) => `从${x}出发`, arrive: (x) => `到达${x}`, spare: (x) => `空余${x}`, undo: '撤销', isNew: '新加入', moved: (x) => `原为${x}`, longer: (x) => `多停留${x}`, shorter: (x) => `少停留${x}`,
  mealOf: { lunch: '午餐', dinner: '晚餐' }, status: { done: '已去过', now: '您在这里' }, booking: { required: '需要提前预约', recommended: '建议提前预约' },
  fee: { ticket: '门票', meal: '餐费', free: '免费入场', unknown: '价格未确认', line: (label, all, n, each) => `${label}${n > 1 ? `${n}位共` : ''}${all}${each.length ? `（${each.map(([who, x]) => `${who}${x}`).join('，')}）` : ''}` },
  openHours: (a, b, last, shop) => `${a}~${b}${shop ? '营业' : '开放'}${last ? `，${last}停止${shop ? '点餐' : '入场'}` : ''}`, always: '全天开放', daylight: '仅限白天', shut: '目前关闭', lastEntry: (x) => `${x}停止入场`,
  swap: '换成别的地方', remove: '去掉', more: '详情', add: '加上', addAnyway: '仍要加入', addAgain: '重新加入', did: { remove: (a) => `去掉${a}`, add: (a) => `加入${a}`, swap: (a, b) => `${a}换成${b}`, undo: '撤销' },
  altsOf: (x) => `可以代替${x}的地方`, altsNote: '换成这些地方，其他安排都不受影响。', choose: '换成这里', keepIt: '保持不变', noAlts: '这个时间没有可以替换的地方。', waiting: '说明结束后马上为您修改。', fromHere: (m) => (m ? `离上一站开车${m}分钟` : '就在上一站旁边'), costDiff: (d, x) => (d ? `比现在${d < 0 ? '少' : '多'}${x}` : '费用与现在相同'),
  budgetFit: '正好等于预算。', budgetLeft: (x) => `预算还剩${x}。`, budgetOver: (x) => `超出预算${x}。`,
  photoBy: (a, l) => `照片：${a}，${l}`, photoOf: (a) => `照片：${a}`, menuPhoto: '菜品示例',
  driver: { open: '给司机看', copy: '复制地址', copied: '已复制', says: (x) => `上面写着：请带我去${x}。名称下面是韩文地址。` },

  map: '地图', fit: '我的路线', whole: '全岛', zoomIn: '放大', zoomOut: '缩小', startMark: '出发', endMark: '到达', bothMark: '出发和到达',

  checks: '行程核对', checkNote: '开放时间、车程和费用都已再次与资料核对。', checkLine: (what, state) => `${what}：${state}`, ok: '没问题', bad: '有问题', care: '请注意',
  check: { hours: '开放时间', travel: '车程', finish: '结束时间', weather: '天气', cost: '费用', repeat: '有无重复', walking: '步行' },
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
  whyNot: { closed_now: '这段时间闭馆', closed_weekday: '当天是固定休息日', closed_monthly: '当天是每月休息日', closed_holiday: '节假日闭馆', user: '您要求去掉', hours: '那个时间已关门或停止入场', rain: '户外景点，下雨不便参观', wind: '大风时危险或关闭', dark: '那个时间天已经黑了', indoor_only: '在户外', partly: '有一部分在户外', steps: '不好走', avoid: '属于您想避开的类型', kids: '不适合小孩', budget: '超出预算', time: '时间不够往返', no_room: '时间排不下', less_fit: '先安排了更符合要求的地方', region: '不在您选择的区域内', clash: '与其他安排时间冲突' },

  all: '全部', placeCount: (n) => `${n}处景点`, placeInfo: '景点信息', addTo: '加入行程', inPlan: (x) => `已安排在${x}`,
  setting: { indoor: '室内', outdoor: '户外', mixed: '室内外' }, rainFit: { fine: '下雨也能参观', partial: '只有一部分能避雨', bad: '下雨不便参观' }, stroller: { ok: '可以通行', partial: '仅部分路段', no: '不便通行', unknown: '未确认' }, walking: { easy: '路好走', some: '有少量不好走的路段', hard: '不好走' },
  info: { hours: '开放时间', closed: '休息日', break: '休息时间', stay: '停留时间', address: '地址', phone: '电话', kids: '带孩子', stroller: '婴儿车', walking: '步行', rain: '雨天', notice: '注意事项', menu: '招牌菜', lastOrder: '最后点餐' }, noClosing: '无固定休息日',
  tip: '小贴士', site: '官方网站', origin: '资料来源', checked: (d) => `${d}确认`, help: '路上需要翻译或旅游咨询时，请拨打1330韩国旅游热线，24小时提供中文服务。',

  wx: { forecast: '按预报', clear: '晴', cloudy: '阴', rain: '雨', 'rain-pm': '下午有雨', wind: '大风' }, wxCast: (x) => `${x}（预报）`, wxNone: '暂无预报', weatherNote: '选择天气后，将按所选天气安排，不再使用预报。', weatherCredit: '天气预报',
  meal1: '餐厅', perPerson: '每人', each: (x) => `每人${x}`, minPeople: (n) => `${n}人起点`, askShop: '请咨询餐厅', askDays: (x) => `周${x}可能休息，请先致电`, shopNote: '菜单、价格和营业时间可能变动，出发前请致电确认。',
  retime: (x) => `从现在（${x}）重新安排`, sizeBig: '放大文字', sizeNormal: '恢复文字大小', reload: '重新加载', tooMany: '请求过多，请一分钟后再试。', paceSaid: { relaxed: '轻松行程', packed: '充实行程' },
  about: ['车程为自驾预计时间。', (d) => `开放时间和价格截至${d}，可能变动，出发前请确认。`],
  credits: '照片、地图和字体来源', mapCredit: '地图和道路', fontCredit: '字体：NAVER的Nanum Gothic、济州特别自治道的济州黑体和Noto Sans。', photoNote: '照片会按画面缩小或裁剪；不允许修改的照片不裁剪。美食照片为菜品示例。',

  talk: { next: '还可以这样说', ph: '想修改或想了解的内容', before: (n) => `之前的${n}条对话`, title: '对话记录' },
  again: '请用中文说', send: '发送', stop: '停止', stopped: '已停止。', failed: '连接已断开，请检查网络后重新发送。', broken: '无法处理该请求。', lost: '之前的行程已过期，请重新告诉我们您的旅行计划。',
  first: { title: '为您安排济州一日行程', sub: '请告诉我们和谁去、去哪里、玩到几点。多日旅行可以一天一天安排。', ph: '例如：和父母在西归浦慢慢玩到下午6点', go: '安排行程', egs: '可以这样说', pick: '选择条件来安排', today: (x) => `今天济州${x}`, anyDay: '今天去哪里？', degrees: (x) => `白天气温${x}。`, fine: (n) => `下雨也能参观的有${n}处。`, seeFine: '看看雨天能去的地方' },

  regionTitle: { 'jeju-si': '济州市', east: '济州东部', south: '西归浦和中文旅游区', west: '济州西部' },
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

  menu: '菜单', dayTitle: (iso, regions) => `${zh.dayShort(iso)} ${regions.length ? zh.list(regions.map((r) => zh.regionTitle[r])) : '济州'}`, finish: '结束', dayEnd: '一天的行程结束', saysRain: (x) => /雨/.test(x), wxAt: (x, rough) => `当时${rough ? '天气' : '气温'}：${x}`,
  left: (x, m) => `离${x}还有${m}`, exact: (x) => `正好在${x}结束`, late: (x, m) => `比${x}晚${m}`, sum: (x) => `共${x}`, sunset: (x) => `日落时间${x}。`,
  leaveLater: '按第一站的开放时间晚一点出发。', nextDoor: '就在旁边',
  stay: (x, m) => `到${x}，${m}`, insteadOf: (x) => `代替${x}`, eat: (k, menu, kids) => `${zh.mealOf[k]}吃${menu}。${kids ? '孩子也适合吃。' : ''}`,
  inRain: { fine: '下雨也能参观。', partial: '下雨时只能参观一部分。', bad: '下雨时不便参观。' }, ifRain: (x) => `下雨就去${x}`,
  swapMeal: '换一家餐厅', elsePlace: '没有喜欢的？请在上方搜索框写“换成能看海的地方”等。', elseMeal: '没有喜欢的？请在上方搜索框写“午餐换成面条”等。',
  longerDay: '多玩一小时', shorterDay: '早一小时结束', costOf: (who) => `${who}的门票和餐费，不含交通费。`, moves: (m, km) => `车程共${m}，${km}公里。`, setBudget: '设定预算',
  undoLast: '撤销刚才的修改', diff: { cost: '总费用', arrive: '到达', finish: '结束' }, rainedOut: (x) => `${x}（雨）`,
  missed: { rain: (n) => `因下雨没有安排的${n}处`, opened: (n) => `现在可以去的${n}处`, other: (n) => `这次没能安排的${n}处`, tab: { rain: (n) => `因雨去掉${n}`, opened: (n) => `现在可去${n}`, other: (n) => `未安排${n}` } }, rainStopped: '按晴天重新安排', openNow: '不下雨，可以去',
  sky: { title: '每小时天气', none: '这一天还没有预报', dry: '无雨', said: '按您设定的天气安排，气温来自预报。', change: '自己选择天气' },
  gallery: { title: (n) => `济州值得去的${n}处`, rain: '下雨也能去', choose: '筛选景点' },
  roundTrip: (x) => `从${x}出发，回到${x}`, fromTo: (a, b) => `从${a}到${b}`, pickInterests: '选择喜好', pickMore: '用餐、步行等更多条件', guessKey: '浅色文字是您没有提到、按默认值设定的条件。',
};

export const TEXT = { ko, en, zh };
