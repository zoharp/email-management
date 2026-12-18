// Date patterns shared by Rich (summaries, key facts) and Amounts (Review cards).
export const MON = '(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
// The whole date (R208): weekday, day range ("Jan 19-20, 2027", "19-20 Jan"), year and time ("at 10:00", "3pm")
const DAY = String.raw`\d{1,2}(?:st|nd|rd|th)?`
const WD = String.raw`(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\.?,?\s)?`
const TIME = String.raw`(?:,?\s(?:at\s)?\d{1,2}(?::\d{2})?\s?[AaPp]\.?[Mm]\.?|,?\s(?:at\s)?\d{1,2}:\d{2})?`
export const DATE = String.raw`(?<![\p{L}\d])(?:` + WD + MON + String.raw`\.?\s` + DAY + String.raw`(?:(?:\s?[-–]\s?|\s(?:and|to|until)\s)(?:` + MON + String.raw`\.?\s)?` + DAY + String.raw`)?(?:,?\s\d{4})?` + TIME
  + '|' + MON + String.raw`\.?\s\d{4}`
  + '|' + WD + DAY + String.raw`(?:(?:\s?[-–]\s?|\s(?:and|to|until)\s)` + DAY + String.raw`)?\s` + MON + String.raw`\.?(?:\s\d{4})?` + TIME
  + '|' + String.raw`\d{4}-\d{2}-\d{2}(?:[\sT]\d{1,2}:\d{2})?)(?![\p{L}\d])`
// A month alone ("targeted for March"; not May) and quarters ("Q1 2027") are dates too (R197)
export const MONTH = '(?<![\\p{L}\\d])(?:January|February|March|April|June|July|August|September|October|November|December|Q[1-4](?:\\s\\d{4})?)(?![\\p{L}\\d])'
