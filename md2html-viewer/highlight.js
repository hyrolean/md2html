/* md2html-viewer / md2html の構文強調表示
    内蔵（md2html.py）: bat / sh / json / ini / python / powershell
    このファイルだけの追加: c / cpp（別名 c++, cc, cxx, h, hpp, hh）
   ------------------------------------------------------------
   このファイルを編集するだけで、**exe をビルドし直さなくても**色や規則が変わります
   （読み込みはアプリの**起動時**。反映には起動し直しが必要）。

   決まり:
     ・HL_RULES のキー名 = Markdown のフェンスの言語名（```json なら json）
     ・各要素は [クラス, 正規表現]。残りの文字列の**先頭から**順に当たり、
       最初に当たったものを <span class="クラス"> で包みます。
     ・クラスは CSS 側（highlight.css、なければ内蔵）で色を決めます。
       .c コメント / .k 命令・キーワード / .v 変数・デコレータ / .s 文字列 / .n 数値
     ・on / off は <html data-hl> で決まり、window.mdhl.on() / off() で切り替えられます。
       （ビューアの 🎨 強調 ボタンがこれを叩きます）
     ・HTML を直接触らず、textContent を自分でエスケープして <span> に組み直しています。
        */
var HL_RULES = {
  bat: [
    ['c', /^(?:rem\b|::)[^\n]*/i],
    ['s', /^"[^"]*"/],
    ['v', /^%[^%\s]*%|^![A-Za-z_][A-Za-z0-9_]*!|^~[~dp][A-Za-z0-9]?(?::[tadx]=)?[^%\s]*%?/],
    ['k', /^@(?:echo|setlocal|endlocal|exit|call|goto|if|for|set|title|pushd|popd)\b/i],
    ['k', /^\.bat\b|^\.cmd\b/i],
    ['n', /^\/[A-Za-z]\b/]
  ],
  sh: [
    ['c', /^#[^\n]*/],
    ['s', /^"[^"]*"|^'[^']*'/],
    ['v', /^\$\{[^}]*\}|^\$[A-Za-z_][A-Za-z0-9_]*|^\$[-?#$!0-9]/],
    ['k', /^(?:if|then|else|elif|fi|for|in|do|done|while|until|case|esac|function|local|export|set|echo|exit|return|continue|break)\b/],
    ['k', /^\[\[?|]]\?/]
  ],
  json: [
    ['c', /^\/\*[\s\S]*?\*\/|^\/\/[^\n]*/],
    ['k', /^"[^"]*"(?=\s*:)/],
    ['s', /^"[^"]*"/],
    ['v', /^(?:true|false|null)\b/],
    ['n', /^-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/]
  ],
  ini: [
    ['c', /^[;#][^\n]*/],
    ['k', /^\[[^\]\n]*\]/],
    ['v', /^[A-Za-z0-9_.\-]+(?=\s*=)/],
    ['s', /^"[^"]*"|^'[^']*'/],
    ['n', /^-?\d+(?:\.\d+)?/]
  ],
  python: [
    ['c', /^#[^\n]*/],
    ['s', /^([rbfu]{0,2})((?:[\x22]{3})[\s\S]*?(?:[\x22]{3})|(?:[\x27]{3})[\s\S]*?(?:[\x27]{3}))/i],   // トリプルクォート
    ['s', /^([rbfu]{0,2})("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')/i],
    ['v', /^@[A-Za-z_][A-Za-z0-9_.]*/],
    ['k', /^(?:def|class|return|yield|if|elif|else|for|while|in|not|and|or|is|import|from|as|with|try|except|finally|raise|pass|break|continue|lambda|global|nonlocal|assert|del|async|await)\b/],
    ['k', /^(?:True|False|None)\b/],
    ['v', /^(?:print|len|range|open|str|int|float|list|dict|set|tuple|enumerate|zip|sorted|sum|min|max|abs|type|isinstance|super|self)\b/],
    ['n', /^\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b/]
  ],
  powershell: [
    ['c', /^<#[\s\S]*?#>|^#[^\n]*/],
    ['s', /^'[^']*'|^"(?:[^"`]|`[\s\S])*"/],
    ['v', /^\$[\{(][^\n]*?[\)\}]|^\$[A-Za-z_][A-Za-z0-9_:]*/],
    ['v', /^\$(?:true|false|null)\b/i],
    ['k', /^(?:function|filter|param|begin|process|end|if|elseif|else|for|foreach|while|do|switch|return|break|continue|try|catch|finally|throw|in|class|enum|trap|exit|workflow)\b/i],
    ['k', /^-(?:eq|ne|gt|lt|ge|le|like|notlike|match|notmatch|replace|contains|notcontains|in|not|and|or|xor|f|is|isnot)\b/i],
    ['k', /^(?:Get|Set|New|Remove|Add|Write|Read|Test|Invoke|Start|Stop|Restart|Install|Uninstall|Import|Export|Select|Where|ForEach|Sort|Group|Format|Out|ConvertTo|ConvertFrom|Copy|Move|Rename|Clear|Show|Send|Wait|Use)-[A-Z][A-Za-z0-9]*\b/],
    // 引数（--mode / --no-toggle / -Raw）。長い方から優先で、-- が 1 本ずつ分解されるのを防ぐ
    ['v', /^--[A-Za-z][A-Za-z0-9-]*|^-[A-Za-z][A-Za-z0-9-]*/],
    // 素の単語・パス（md2html.py / themes\plain.css など）。これを最後に食わせると
    // 単語の途中がキーワード（in / do / if）に化けなくなる
    ['p', /^[A-Za-z_][A-Za-z0-9_.\-\\]*/]
  ]
};
// フェンスに書かれやすい別名
HL_RULES.ps1 = HL_RULES.powershell;
HL_RULES.pwsh = HL_RULES.powershell;
function hlEsc(t) {
  return t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}
function hlRun(text, rules) {
  var out = '', rest = text, hit, i, m;
  while (rest.length) {
    hit = null;
    for (i = 0; i < rules.length; i++) {
      m = rules[i][1].exec(rest);
      if (m && m[0].length) { hit = [rules[i][0], m[0]]; break; }
    }
    if (!hit) { out += hlEsc(rest.charAt(0)); rest = rest.slice(1); continue; }
    out += '<span class="' + hit[0] + '">' + hlEsc(hit[1]) + '</span>';
    rest = rest.slice(hit[1].length);
  }
  return out;
}
function hlBlocks(root) {
  return (root || document).querySelectorAll('pre code[class^="language-"]');
}
function hlEnabled() {
  return document.documentElement.getAttribute('data-hl') !== 'off';
}
function hlApply(root) {
  var blocks = hlBlocks(root);
  for (var i = 0; i < blocks.length; i++) {
    var b = blocks[i];
    if (b.dataset.hl) continue;                    // 加工済みをもう一度触らない（無限ループ防止）
    var lang = b.className.replace('language-', '').split(/\s+/)[0];
    var rules = HL_RULES[lang];
    if (rules) {
      b.dataset.raw = b.textContent;               // off のときに戻す元
      b.dataset.hl = lang;
      b.innerHTML = hlRun(b.dataset.raw, rules);
    }
  }
}
function hlClear(root) {
  var blocks = hlBlocks(root);
  for (var i = 0; i < blocks.length; i++) {
    var b = blocks[i];
    if (!b.dataset.hl) continue;
    b.textContent = b.dataset.raw;
    delete b.dataset.hl;
    delete b.dataset.raw;
  }
}
function hlRefresh() {
  if (hlEnabled()) { hlApply(document); } else { hlClear(document); }
}
window.mdhl = {
  on: function () { document.documentElement.setAttribute('data-hl', 'on'); hlApply(document); },
  off: function () { document.documentElement.setAttribute('data-hl', 'off'); hlClear(document); }
};
function hlWatch() {
  hlRefresh();
  var p = document.getElementById('preview');
  if (!p || p.dataset.hlwatch) return;
  p.dataset.hlwatch = '1';
  // プレビューは打ち込みのたびに描き直されるので、変化を見張って再適用する
  new MutationObserver(function () { hlRefresh(); }).observe(p, { childList: true, subtree: true });
}
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', hlWatch);
} else { hlWatch(); }
/* ---- ここから追加言語（内蔵規則には含まれない） ---------------------------- */

/* C / C++：コメント → プリプロセッサ → 文字列 → 数値 → キーワード の順で当てる。
   数値は必ず単語として拾う（int2 の 2 が化けないようにする）。 */
HL_RULES.c = [
  ['c', /^\/\/[^\n]*|^\/\*[\s\S]*?\*\//],
  ['k', /^#\s*(?:include|define|undef|ifdef|ifndef|endif|if|elif|else|pragma|error|warning|line)\b/],
  ['s', /^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)*'/],
  ['n', /^(?:0[xX][0-9a-fA-F]+|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)[uUlLfF]*/],
  ['v', /^(?:int|char|short|long|float|double|void|signed|unsigned|size_t|ssize_t|ptrdiff_t|wchar_t|bool|FILE|size_type)\b/],
  ['k', /^(?:auto|const|static|extern|register|volatile|inline|restrict|struct|union|enum|typedef|sizeof|goto|break|continue|return|if|else|switch|case|default|for|while|do)\b/],
  ['v', /^(?:NULL|EOF|stdin|stdout|stderr|true|false)\b/],
  ['v', /^(?:printf|fprintf|sprintf|snprintf|scanf|fscanf|sscanf|malloc|calloc|realloc|free|memcpy|memmove|memset|strlen|strcpy|strncpy|strcmp|strncmp|strcat|fopen|fclose|fread|fwrite|fgets|fputs|fgetc|fputc|exit|abort)\b/]
];
/* C++ は C の規則に上乗せ（ concat なので順序は c → 追加 の順に評価される） */
HL_RULES.cpp = HL_RULES.c.concat([
  ['v', /^(?:class|struct|public|private|protected|virtual|override|final|template|typename|namespace|using|new|delete|try|catch|throw|friend|operator|explicit|constexpr|consteval|constinit|noexcept|decltype|auto|mutable|static_assert|static_cast|dynamic_cast|reinterpret_cast|const_cast|nullptr|this)\b/],
  ['v', /^(?:std|string|vector|map|unordered_map|set|pair|array|unique_ptr|shared_ptr|make_unique|make_shared|cout|cin|cerr|endl|move|forward|sort|find|begin|end|push_back|emplace_back|size|empty)\b/]
]);
/* フェンスに書かれやすい別名 */
HL_RULES['c++'] = HL_RULES.cpp;
HL_RULES.cc = HL_RULES.cpp;
HL_RULES.cxx = HL_RULES.cpp;
HL_RULES.h = HL_RULES.c;
HL_RULES.hpp = HL_RULES.cpp;
HL_RULES.hh = HL_RULES.cpp;
