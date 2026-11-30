/** All UI text (Hebrew). Server reasons arrive in Hebrew from the API. */

export const STATUS_LABELS: Record<string, string> = {
  PENDING: 'ממתין',
  PROCESSING: 'בעיבוד',
  COMPLETED: 'הושלם',
  REVIEW_REQUIRED: 'נדרשת בדיקה',
  FAILED: 'נכשל',
}

export const OUTCOME_LABELS: Record<string, string> = {
  ACCEPTED: 'התקבלה',
  DUPLICATE: 'כפילות',
  CONFLICT: 'התנגשות',
  INVALID: 'שגויה',
}

export const ROLE_LABELS: Record<string, string> = {
  ops: 'תפעול',
  banker: 'בנקאי',
  manager: 'מנהל',
}

export const BRANCH_LABELS: Record<string, string> = {
  NORTH: 'צפון',
  SOUTH: 'דרום',
}

export const ATTEMPT_KIND_LABELS: Record<string, string> = { PROCESS: 'עיבוד', RETRY: 'ניסיון חוזר' }
export const ATTEMPT_STATE_LABELS: Record<string, string> = { QUEUED: 'בתור', RUNNING: 'רץ', DONE: 'הסתיים' }

export function branchLabel(branch: string | null | undefined): string {
  return branch ? `סניף ${BRANCH_LABELS[branch] ?? branch}` : 'כל הסניפים'
}

/** Hebrew counted nouns: n=1 uses the singular form ("הפקדה אחת"), otherwise "4 הפקדות". */
export function count(n: number, one: string, many: string): string {
  return n === 1 ? one : `${n} ${many}`
}
export const deposits = (n: number) => count(n, 'הפקדה אחת', 'הפקדות')
export const rows = (n: number) => count(n, 'שורה אחת', 'שורות')

export const t = {
  appName: 'תפעול הפקדות',
  nav: { imports: 'קליטה', deposits: 'הפקדות', assistant: 'עוזר', main: 'ניווט ראשי' },
  signedInAs: 'מחובר כ',
  serverIdentity: 'התפקיד והסניף כפי שנקבעו בשרת',
  loading: 'טוען…',
  notFoundPage: 'הדף לא נמצא',
  goToDeposits: 'מעבר להפקדות',
  unreachable: 'אין חיבור לשרת. האם השרת פועל?',
  requestFailed: (status: number) => `הבקשה נכשלה (${status})`,

  imports: {
    title: 'קליטת הפקדות',
    subtitle: 'טעינת קבצי הפקדות ובדיקת הטיפול בכל שורה.',
    opsOnly: 'רק משתמשי תפעול יכולים לקלוט קבצים ולצפות באצוות הקליטה. החליפו למשתמש ops בכותרת, או עברו ל',
    opsOnlySuffix: ' כדי לעבד את ההפקדות הממתינות בסניף שלכם.',
    uploadTitle: 'העלאת קובץ הפקדות',
    uploadHint: 'קובץ ‎.xlsx‎ עם גיליון "Deposits" · עד 5MB',
    dragHere: 'גררו קובץ לכאן',
    or: 'או',
    chooseFile: 'בחירת קובץ',
    uploading: 'מעלה…',
    uploaded: (name: string, published: number, invalid: number) =>
      `${name}: ${rows(published)} נשלחו לעיבוד, ${count(invalid, 'שורה שגויה אחת', 'שורות שגויות')}.`,
    badType: 'יש לבחור קובץ Excel בפורמט ‎.xlsx‎.',
    tooLarge: 'הקובץ גדול מ-5MB.',
    empty: 'הקובץ ריק.',
    batchesTitle: 'אצוות קליטה',
    noBatches: 'עדיין לא נקלטו קבצים.',
    cols: { uploaded: 'מועד העלאה', file: 'קובץ', by: 'הועלה ע״י', rows: 'שורות', invalid: 'שגויות', batch: 'אצווה' },
  },

  importDetail: {
    back: '→ חזרה לקליטה',
    batch: 'אצווה',
    meta: (file: string, by: string, total: number) => `${file} · הועלה ע״י ${by} · ${rows(total)}`,
    complete: 'הקליטה הושלמה',
    inProgress: 'השורות בעיבוד…',
    tiles: { accepted: 'התקבלו', duplicates: 'כפילויות', conflicts: 'התנגשויות', invalid: 'שגויות', pending: 'ממתינות' },
    progressLabel: 'שורות שטופלו',
    acceptedNote: (n: number) => `${deposits(n)} שהתקבלו נמצאות כעת בסטטוס "ממתין". בנקאי מהסניף של כל הפקדה מעבד אותן ממסך `,
    rowResults: 'תוצאות לפי שורה',
    filterByOutcome: 'סינון לפי תוצאה',
    all: 'הכל',
    noRowsWithOutcome: 'אין שורות עם תוצאה זו.',
    waitingRows: 'ממתין לעיבוד השורות…',
    missingId: '(חסר)',
    notFound: 'אצוות הקליטה לא נמצאה.',
    cols: { row: 'שורה', depositId: 'מזהה הפקדה', outcome: 'תוצאה', reason: 'סיבה' },
  },

  deposits: {
    title: 'הפקדות',
    subtitle: (scope: string) => `${scope} · תצוגה של כל ההפקדות בתחום ההרשאה שלך`,
    filterByStatus: 'סינון לפי סטטוס',
    all: 'הכל',
    search: 'חיפוש לפי מזהה הפקדה',
    noMatch: 'אין הפקדות שתואמות לסינון.',
    noneYet: 'עדיין אין הפקדות. צוות התפעול קולט אותן במסך הקליטה.',
    showing: (shown: number, total: number) => `מוצגות ${shown} מתוך ${total}. צמצמו את החיפוש כדי לראות עוד.`,
    cols: {
      deposit: 'הפקדה',
      customer: 'לקוח',
      branch: 'סניף',
      amount: 'סכום',
      received: 'התקבלה',
      status: 'סטטוס',
      decision: 'החלטה',
    },
    pending: {
      title: 'ממתינות לעיבוד',
      count: (n: number) => count(n, 'הפקדה ממתינה אחת', 'הפקדות ממתינות'),
      batch: 'אצווה',
      process: (n: number) => `עיבוד ${deposits(n)}`,
      queuing: 'שולח לעיבוד…',
      queuedRow: (n: number) => `${deposits(n)} בתור`,
      waiting: 'ממתינות למעבד',
      queued: (n: number) => `${deposits(n)} נשלחו לעיבוד.`,
      inFlight: (n: number) => `${deposits(n)} כבר בעיבוד.`,
      nothing: 'אין עוד הפקדות לעיבוד באצווה זו.',
      failed: (msg: string) => `לא ניתן היה להתחיל את העיבוד: ${msg}`,
    },
  },

  depositDetail: {
    back: '→ חזרה להפקדות',
    deposit: 'הפקדה',
    amount: 'סכום',
    updating: 'מתעדכן…',
    details: 'פרטים',
    fields: {
      customer: 'לקוח',
      branch: 'סניף',
      currency: 'מטבע',
      received: 'התקבלה',
      imported: 'נקלטה',
      lastUpdate: 'עדכון אחרון',
    },
    importedFrom: (batch: string, row: number) => `אצווה ${batch}, שורה ${row}`,
    decision: 'החלטה',
    notProcessed: 'ההפקדה טרם עובדה. בנקאי מהסניף מתחיל את העיבוד ממסך ההפקדות.',
    noDecision: 'עדיין אין החלטה.',
    retry: 'ניסיון חוזר',
    retrying: 'שולח ניסיון חוזר…',
    retryQueued: (id: string) => `ניסיון חוזר עבור ${id} נשלח.`,
    retryFailed: (msg: string) => `הניסיון החוזר נכשל: ${msg}`,
    onlyBankers: 'רק בנקאי או מנהל מהסניף יכולים לבצע ניסיון חוזר.',
    retryInFlight: 'ניסיון חוזר כבר מתבצע.',
    history: 'היסטוריית סטטוסים',
    attempts: 'ניסיונות עיבוד',
    noAttempts: 'עדיין לא היו ניסיונות עיבוד.',
    createdAs: 'נוצרה בסטטוס',
    by: 'ע״י',
    askAssistant: 'שאלו את העוזר על הפקדה זו',
    notFound: 'ההפקדה לא נמצאה, או שאינה שייכת לסניף שלך.',
    cols: { kind: 'סוג', state: 'מצב', result: 'תוצאה', requestedBy: 'ביקש', requested: 'מועד בקשה', finished: 'הסתיים' },
  },

  assistant: {
    title: 'עוזר לבנקאי',
    subtitle: 'שאלות על הפקדות ועל נוהלי הבנק. העוזר פועל בהרשאת קריאה בלבד, לפי ההרשאות שלך.',
    placeholder: 'כתבו שאלה…',
    ask: 'שליחה',
    asking: 'חושב…',
    depositContext: 'הקשר: הפקדה',
    clearContext: 'הסרת ההקשר',
    suggestions: 'שאלות לדוגמה',
    sources: 'מקורות',
    archived: 'ארכיון',
    trace: 'מה העוזר עשה',
    noTools: 'העוזר ענה בלי להפעיל כלים.',
    toolNames: { get_deposit: 'שליפת הפקדה', search_policies: 'חיפוש בנהלים' } as Record<string, string>,
    you: 'את/ה',
    assistantName: 'העוזר',
    empty: 'שאלו שאלה על הפקדה או על נוהל.',
    newChat: 'שיחה חדשה',
    failed: (msg: string) => `השאלה נכשלה: ${msg}`,
    unverified: 'הפניות שלא אומתו מול הנהלים הושמטו',
    examples: [
      'מה עושים כשאותה הפקדה מופיעה פעמיים עם סכום שונה?',
      'מהו הסף הנוכחי להעברת הפקדה לבדיקה ידנית?',
      'מהו קוד הניתוב להעברת הפקדות לצוות הבדיקה?',
      'מהו שער הריבית על פיקדון לשנה?',
      'למה D1002 הועברה לבדיקה?',
    ],
  },
}
