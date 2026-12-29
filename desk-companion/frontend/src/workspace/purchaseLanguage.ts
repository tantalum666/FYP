import words from "../../../backend/desk/data/purchase-history-language.json" with { type: "json" };

const history = [words.all, words.flights, words.shop, words.hotels].map(
  (pattern) => new RegExp("^(?:" + pattern + ")$", "i"),
);
const normalize = (text: string) =>
  text
    .normalize("NFKC")
    .trim()
    .replace(/[？?。.!！]+$/u, "")
    .trim()
    .toLowerCase();

export const opensPurchaseHistory = (text: string) =>
  history.some((pattern) => pattern.test(normalize(text)));
export const browsesTestShop = (text: string) =>
  words.browse.includes(normalize(text));

const repeatShop = new RegExp("^(?:" + words.repeat + ")$", "i");
export const repeatsShop = (text: string) => repeatShop.test(normalize(text));
