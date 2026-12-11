export const langs = ["en", "ru", "uk", "de", "fr", "ja", "uz", "kk"] as const;

export type Lang = (typeof langs)[number];

type Value = string | ((...args: never[]) => string);

export type Shape<T> = { [K in keyof T]: T[K] extends string ? string : T[K] };

export function strings<T extends Record<string, Value>>(en: T, rest: Record<Exclude<Lang, "en">, NoInfer<Shape<T>>>) {
  return { en: en as Shape<T>, ...rest };
}

type Forms = Partial<Record<Intl.LDMLPluralRule, string>> & { other: string };

export function plural(lang: Lang, n: number, forms: Forms) {
  const form = forms[new Intl.PluralRules(lang).select(n)] ?? forms.other;
  return form.replace("#", new Intl.NumberFormat(lang).format(n));
}
