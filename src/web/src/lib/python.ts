export function highlightDiff(lines: string[]) {
  const keywords = new Set([
    "as", "assert", "async", "await", "break", "case", "class", "continue", "def", "del", "elif", "else", "except", "finally", "for", "global", "if", "lambda", "match", "nonlocal", "pass", "raise", "return", "try", "while", "with", "yield",
  ]);
  const constants = new Set(["True", "False", "None"]);
  const namespace = new Set(["import", "from"]);
  const words = new Set(["and", "or", "not", "in", "is"]);
  const pseudo = new Set(["self", "cls", "__name__", "__file__", "__class__", "__doc__"]);
  const builtins = new Set([
    "abs", "all", "any", "ascii", "bin", "bool", "breakpoint", "bytearray", "bytes", "callable", "chr", "classmethod", "compile", "complex", "delattr", "dict", "dir", "divmod", "enumerate", "eval", "exec", "filter", "float", "format", "frozenset", "getattr", "globals", "hasattr", "hash", "help", "hex", "id", "input", "int", "isinstance", "issubclass", "iter", "len", "list", "locals", "map", "max", "memoryview", "min", "next", "object", "oct", "open", "ord", "pow", "print", "property", "range", "repr", "reversed", "round", "set", "setattr", "slice", "sorted", "staticmethod", "str", "sum", "super", "tuple", "type", "vars", "zip", "Exception", "BaseException", "ValueError", "TypeError", "KeyError", "IndexError", "AttributeError", "RuntimeError", "StopIteration", "NotImplementedError", "OSError", "ImportError", "asyncio",
  ]);
  const token = /(#.*)|([rRbBuUfF]{0,2})("""|'''|"(?:\\.|[^"\\])*"?|'(?:\\.|[^'\\])*'?)|(0[xX][\da-fA-F_]+|0[oObB][\d_]+|(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)(?:[eE][+-]?\d+)?[jJ]?)|(@[\p{L}_][\p{L}\p{N}_.]*)|([\p{L}_][\p{L}\p{N}_]*)|(\s+)|(->|\*\*=?|\/\/=?|<<=?|>>=?|[-+*/%&|^~<>=!:@]=?)|([()[\]{},.;\\])/uy;
  const escape = (text: string) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const wrap = (css: string, text: string) => (css ? `<span class="${css}">${escape(text)}</span>` : escape(text));
  type State = { quote: string; css: string } | null;

  const paint = (line: string, state: State): [string, State] => {
    let out = "";
    let at = 0;
    let open = state;
    let next = "";
    let first = true;
    while (at < line.length) {
      if (open) {
        const end = line.indexOf(open.quote, at);
        if (end < 0) {
          out += wrap(open.css, line.slice(at));
          return [out, open];
        }
        out += wrap(open.css, line.slice(at, end + 3));
        at = end + 3;
        open = null;
        first = false;
        continue;
      }
      token.lastIndex = at;
      const match = token.exec(line);
      if (!match) {
        out += escape(line[at]!);
        at += 1;
        first = false;
        continue;
      }
      const [all, comment, prefix, string, number, decorator, name, space, operator, punctuation] = match;
      at += all.length;
      if (comment) out += wrap("c1", comment);
      else if (string !== undefined) {
        if (prefix) out += wrap("sa", prefix);
        if (string === '"""' || string === "'''") {
          const css = first ? "sd" : string === '"""' ? "s2" : "s1";
          const end = line.indexOf(string, at);
          if (end < 0) {
            out += wrap(css, line.slice(at - 3));
            return [out, { quote: string, css }];
          }
          out += wrap(css, line.slice(at - 3, end + 3));
          at = end + 3;
        } else out += wrap(string.startsWith('"') ? "s2" : "s1", string);
      } else if (number) out += wrap(/^0[xX]/.test(number) ? "mh" : /[.eEjJ]/.test(number) ? "mf" : "mi", number);
      else if (decorator) out += wrap("nd", decorator);
      else if (name) {
        const css = next || (keywords.has(name) ? "k" : constants.has(name) ? "kc" : namespace.has(name) ? "kn" : words.has(name) ? "ow" : pseudo.has(name) ? "bp" : builtins.has(name) ? "nb" : "n");
        out += wrap(css, name);
        next = name === "def" ? (line.slice(at).match(/^\s+__\w+__\b/) ? "fm" : "nf") : name === "class" ? "nc" : "";
      } else if (space) out += space;
      else if (operator) out += wrap("o", operator);
      else if (punctuation) out += wrap("p", punctuation);
      else out += escape(all);
      if (!space) first = false;
    }
    return [out, open];
  };

  let before: State = null;
  let after: State = null;
  const out: string[] = [];
  const step = (line: string) => {
    if (line.startsWith("@@") || line.startsWith("+++") || line.startsWith("---") || line.startsWith("diff ") || line.startsWith("index ")) {
      before = null;
      after = null;
      return escape(line);
    }
    const mark = line[0];
    const code = line.slice(1);
    if (mark === "+") {
      const [html, state] = paint(code, after);
      after = state;
      return html;
    }
    if (mark === "-") {
      const [html, state] = paint(code, before);
      before = state;
      return html;
    }
    const [html, state] = paint(code, after);
    before = before?.quote === after?.quote ? state : paint(code, before)[1];
    after = state;
    return html;
  };
  return (end: number) => {
    for (let index = out.length, last = Math.min(end, lines.length); index < last; index++) out.push(step(lines[index]!));
    return out;
  };
}
