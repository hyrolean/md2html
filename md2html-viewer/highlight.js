/* md2html-viewer / md2html の構文強調表示
    exe 内蔵（md2html.py）: bat / sh / json / ini / powershell（別名 ps1, pwsh）
    このファイル側（= exe を再ビルド不要で編集できる）:
                 python / typescript(ts, tsx) / javascript(js, jsx) / java /
                 csharp(cs, c#) / pascal(pas, delphi) / go / ruby(rb) / perl(pl) /
                 php / cobol(cob) / vb(vba, vbscript, vbs, vbnet, basic) /
                 plsql(sql, pls, oracle) / c / cpp(c++, cc, cxx, h, hpp, hh) /
                 xml(html, htm, xhtml, svg) / rust(rs) / kotlin(kt) / haskell(hs) / r(rscript, R) / zig / lisp(cl, elisp) / fortran(f90, f95, for) / sql(mysql, postgres, sqlite) / makefile(make, mk, mak) / scala(sc, sbt)
   ------------------------------------------------------------
   このファイルを編集するだけで、**exe をビルドし直さなくても**色や規則が変わります
   （描画のたびにこのファイルを読み直すので、アプリの**再起動は不要**）。
   HTML に書き出すときは、その Markdown のフェンスに出た言語の規則だけが埋め込まれます
   （全部載せにしたいときは `md2html.py --hl-full`）。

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
    // 素の識別子。これを最後に食わせないと、1 文字ずつ進んだ地点で
    // main の末尾 "in" や done の途中がキーワードに化ける
    ['p', /^[A-Za-z_][A-Za-z0-9_]*/]
  ],
  bash: [
    ['c', /^#[^\n]*/],
    ['s', /^"[^"]*"|^'[^']*'/],
    // $( … ) のコマンド置換も変数に含める（sh 側は $name まで）
    ['v', /^\$\{[^}]*\}|^\$\([^)]*\)|^\$[A-Za-z_][A-Za-z0-9_]*|^\$[-?#$!0-9]/],
    ['k', /^(?:if|then|else|elif|fi|for|in|do|done|while|until|case|esac|function|local|export|set|echo|exit|return|continue|break|declare|typeset|readonly|unset|source|alias|unalias|shift|trap|select|coproc|eval|printf|test|time)\b/],
    // [[ ]] は bash 固有の語（sh 側は角括弧を塗らない）
    ['k', /^\[\[|^\]\]/],
    ['p', /^[A-Za-z_][A-Za-z0-9_]*/]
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
  if (hlEnabled()) { hlApply(document); hlCopyAdd(); } else { hlClear(document); hlCopyOff(); }
}
/* ---- コピー用ボタン（コードブロックにマウスを載せると浮かぶ） ----
   強調表示の仕組みと同じスクリプトに入れているので、--no-highlight や
   highlight.js を外したファイルではボタンも出ない（軽量なまま）。 */
function hlCopyAdd() {
  var pres = document.querySelectorAll('pre');
  for (var i = 0; i < pres.length; i++) {
    var p = pres[i];
    if (p.querySelector(':scope > .md-copy')) continue;
    var b = document.createElement('button');
    b.className = 'md-copy';
    b.type = 'button';
    b.textContent = '⧉ コピー';
    b.setAttribute('aria-label', 'このコードをコピー');
    p.appendChild(b);
  }
}
function hlCopyOff() {
  var bs = document.querySelectorAll('pre > .md-copy');
  for (var i = 0; i < bs.length; i++) { bs[i].parentNode.removeChild(bs[i]); }
}
function hlCopyText(t) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(t).then(null, function () { hlCopyFallback(t); });
    return;
  }
  hlCopyFallback(t);
}
function hlCopyFallback(t) {
  var ta = document.createElement('textarea');
  ta.value = t;
  ta.style.position = 'fixed'; ta.style.left = '-9999px';
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand('copy'); } catch (err) {}
  document.body.removeChild(ta);
}
document.addEventListener('click', function (e) {
  var b = e.target.closest ? e.target.closest('button.md-copy') : null;
  if (!b) return;
  var code = b.parentNode.querySelector('code');
  hlCopyText(code ? code.textContent : '');
  b.textContent = 'コピーしました';
  setTimeout(function () { b.textContent = '⧉ コピー'; }, 1200);
});
window.mdhl = {
  on: function () { document.documentElement.setAttribute('data-hl', 'on'); hlRefresh(); },
  off: function () { document.documentElement.setAttribute('data-hl', 'off'); hlRefresh(); }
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
/* ---- ここから追加言語（exe 内蔵の bat / sh / json / ini / powershell 以外）。      ----
       このファイルに有る物だけなので、追加・修正はビルド不要で即反映される。          ---- */

HL_RULES.python = [
  ['c', /^#[^\n]*/],
  ['s', /^([rbfu]{0,2})((?:[\x22]{3})[\s\S]*?(?:[\x22]{3})|(?:[\x27]{3})[\s\S]*?(?:[\x27]{3}))/i],   // トリプルクォート
  ['s', /^([rbfu]{0,2})("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')/i],
  ['v', /^@[A-Za-z_][A-Za-z0-9_.]*/],
  ['k', /^(?:def|class|return|yield|if|elif|else|for|while|in|not|and|or|is|import|from|as|with|try|except|finally|raise|pass|break|continue|lambda|global|nonlocal|assert|del|async|await)\b/],
  ['k', /^(?:True|False|None)\b/],
  ['v', /^(?:print|len|range|open|str|int|float|list|dict|set|tuple|enumerate|zip|sorted|sum|min|max|abs|type|isinstance|super|self)\b/],
  ['n', /^\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b/],
  // 素の識別子（os / path / listdir など）。これを最後に食わせないと、
  // 1 文字ずつ進んだ地点で endswith の with や join の in がキーワードに化ける
  ['p', /^[A-Za-z_][A-Za-z0-9_]*/]
];

HL_RULES.typescript = [
  ['c', /^\/\/[^\n]*|^\/\*[\s\S]*?\*\//],
  // テンプレートリテラルは改行を跨ぐので最初の方でまとめて拾う
  ['s', /^`(?:[^`\\]|\\[\s\S])*`|^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)*'|^'(?:[^'\\]|\\.)*'/],
  ['v', /^(?:string|number|boolean|bigint|symbol|any|unknown|never|void|object|Array|Record|Promise|Map|Set|Partial|Required|Readonly|Pick|Omit|ReturnType|console|JSON|Math|Date)\b/],
  ['k', /^(?:const|let|var|function|return|if|else|for|while|do|switch|case|default|break|continue|new|delete|typeof|instanceof|in|of|class|extends|implements|interface|type|enum|namespace|declare|abstract|public|private|protected|readonly|static|get|set|as|from|import|export|require|async|await|yield|try|catch|finally|throw|this|super|null|undefined|true|false)\b/],
  ['n', /^(?:0[xXbBoO][0-9a-fA-F_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)(?:n|f)?\b/],
  // 素の識別子（python と同じ受け皿。メンバ名・単語の途中を食わせる）
  ['p', /^[A-Za-z_$][A-Za-z0-9_$]*/]
];

HL_RULES.javascript = [
  ['c', /^\/\/[^\n]*|^\/\*[\s\S]*?\*\//],
  // テンプレートリテラルは改行を跨ぐので最初にまとめて拾う
  ['s', /^`(?:[^`\\]|\\[\s\S])*`|^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)*'/],
  ['v', /^(?:console|JSON|Math|Date|Array|Object|String|Number|Boolean|Promise|Map|Set|WeakMap|RegExp|Error|Symbol|globalThis|window|document)\b/],
  ['k', /^(?:const|let|var|function|return|if|else|for|while|do|switch|case|default|break|continue|new|delete|typeof|instanceof|in|of|class|extends|super|this|get|set|static|async|await|yield|try|catch|finally|throw|import|export|from|as|void|null|undefined|true|false)\b/],
  ['n', /^(?:0[xXbBoO][0-9a-fA-F_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)(?:n)?\b/],
  ['p', /^[A-Za-z_$][A-Za-z0-9_$]*/]
];

HL_RULES.java = [
  ['c', /^\/\/[^\n]*|^\/\*[\s\S]*?\*\//],
  ['s', /^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)*'/],
  ['v', /^@[A-Za-z_][A-Za-z0-9_.]*/],
  ['v', /^(?:String|Integer|Long|Double|Float|Boolean|Character|Byte|Short|Object|List|ArrayList|Map|HashMap|Set|HashSet|Optional|Stream|Collections|Arrays|System|Objects|StringBuilder|StringBuffer|Thread|Runnable|Exception|RuntimeException|IOException|File)\b/],
  ['k', /^(?:public|private|protected|static|final|abstract|class|interface|enum|record|extends|implements|import|package|new|this|super|return|if|else|for|while|do|switch|case|default|break|continue|try|catch|finally|throw|throws|synchronized|volatile|transient|native|instanceof|assert|void|boolean|byte|short|int|long|float|double|char|var|true|false|null)\b/],
  ['n', /^(?:0[xX][0-9a-fA-F_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)[lLfFdD]?\b/],
  ['p', /^[A-Za-z_$][A-Za-z0-9_$]*/]
];

HL_RULES.csharp = [
  ['c', /^\/\/[^\n]*|^\/\*[\s\S]*?\*\//],
  // 逐語リテラル @"..." は改行を跨ぐので先に拾う
  ['s', /^@"(?:[^"]|"")*"|^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)*'/],
  ['v', /^(?:string|int|long|short|byte|sbyte|uint|ulong|ushort|bool|char|float|double|decimal|object|void|var|dynamic|Task|List|Dictionary|Array|Enumerable|String|Console|Math|DateTime|StringBuilder|Exception)\b/],
  ['k', /^(?:public|private|protected|internal|static|readonly|const|abstract|sealed|partial|override|virtual|new|class|struct|interface|enum|record|namespace|using|goto|return|if|else|for|foreach|while|do|switch|case|default|break|continue|in|out|ref|params|try|catch|finally|throw|is|as|typeof|sizeof|checked|unchecked|unsafe|lock|yield|async|await|get|set|init|this|base|true|false|null|operator|implicit|explicit|delegate|event)\b/],
  ['n', /^(?:0[xXbB][0-9a-fA-F_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)[fFdDmMuUlL]{0,2}\b/],
  ['p', /^[A-Za-z_][A-Za-z0-9_]*/]
];

HL_RULES.pascal = [
  ['c', /^\/\/[^\n]*|^\{[\s\S]*?\}|^\(\*[\s\S]*?\*\)/],
  // パスカルは ' の中は '' と書く
  ['s', /^'(?:[^']|'')*'/],
  ['v', /^(?:Integer|Cardinal|LongInt|ShortInt|Byte|Word|Int64|QWord|Real|Single|Double|Extended|Boolean|ByteBool|WordBool|LongBool|Char|AnsiChar|WideChar|String|AnsiString|WideString|UnicodeString|PChar|Pointer|TObject|TList|TStringList|TStrings|TArray|Exception)\b/i],
  ['k', /^(?:program|unit|library|uses|interface|implementation|type|const|var|label|begin|end|array|file|record|set|packed|procedure|function|constructor|destructor|property|class|object|private|protected|public|published|ancestor|override|virtual|abstract|sealed|inline|if|then|else|case|of|while|do|repeat|until|for|to|downto|with|try|except|finally|raise|on|goto|exit|break|continue|nil|true|false|and|or|xor|not|div|mod|in|is|as|shl|shr|initialization|finalization|out|result|self)\b/i],
  ['n', /^(?:\$[0-9a-fA-F]+|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)/],
  ['p', /^[A-Za-z_][A-Za-z0-9_]*/]
];

HL_RULES.go = [
  ['c', /^\/\/[^\n]*|^\/\*[\s\S]*?\*\//],
  // バッククォートは raw 文字列（改行 OK）
  ['s', /^`[^`]*`|^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)*'/],
  ['v', /^(?:int|int8|int16|int32|int64|uint|uint8|uint16|uint32|uint64|uintptr|float32|float64|complex64|complex128|string|bool|byte|rune|error|any)\b/],
  ['v', /^(?:fmt|strings|strconv|os|errors|sort|sync|time|math|bytes|bufio|context|json|http|io|regexp|atomic)\b/],
  ['k', /^(?:package|import|func|var|const|type|struct|interface|map|chan|go|defer|return|if|else|for|range|switch|case|default|select|break|continue|goto|fallthrough|nil|true|false|make|new|len|cap|append|copy|delete|close|panic|recover|complex|real|imag|print|println)\b/],
  ['n', /^(?:0[xXoObB][0-9a-fA-F_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)/],
  ['p', /^[A-Za-z_][A-Za-z0-9_]*/]
];

HL_RULES.ruby = [
  ['c', /^#[^\n]*|^=begin[\s\S]*?^=end/m],
  ['s', /^%[wWiIqQr]?[\[\{\(<"'](?:[^)\}>\\\n]|\\.)*[\]\}>"']|^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)*'/],
  // 名前解決の `::`（Demo::Runner）を先に素通し。でないと右の `:` がシンボル規則に拾われる
  ['p', /^::/],
  ['s', /^:[A-Za-z_][A-Za-z0-9_]*[?!]?/],
['v', /^(?:puts|print|p|pp|require|require_relative|include|extend|attr_accessor|attr_reader|attr_writer|define_method|instance_variable_get|instance_variable_set|to_s|to_i|to_f|inspect)\b/],
  ['k', /^(?:def|end|class|module|if|elsif|else|unless|case|when|then|while|until|for|in|do|begin|rescue|ensure|retry|raise|return|yield|block_given|lambda|proc|new|self|super|nil|true|false|and|or|not|defined|alias|undef|break|next|redo|require|__FILE__|__dir__)\b/],
  ['n', /^(?:0[xXoObB][0-9a-fA-F_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)/],
  ['p', /^[A-Za-z_][A-Za-z0-9_]*[?!]?/]
];

HL_RULES.perl = [
  ['c', /^#[^\n]*/],
  ['s', /^q[qrw]?[\[\{\(<"'](?:[^)\}>\\\n]|\\.)*[\]\}>"']|^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)*'/],
  ['v', /^[$@%][A-Za-z_][A-Za-z0-9_:]*|^[$@%][*!&]?|^[$_][A-Za-z0-9_]*/],
  ['v', /^(?:use|strict|warnings|Carp|Exporter|Getopt|Stdout|Data::Dumper)\b/],
  ['k', /^(?:my|our|local|sub|if|elsif|else|unless|while|until|for|foreach|do|last|next|redo|return|goto|and|or|not|xor|eq|ne|lt|gt|le|ge|cmp|undef|defined|exists|delete|eval|die|warn|print|printf|say|open|close|opendir|closedir|read|write|push|pop|shift|unshift|splice|keys|values|each|sort|reverse|map|grep|join|split|chomp|chop|require|package|BEGIN|END)\b/],
  ['n', /^(?:0[xX][0-9a-fA-F]+|0[bB][01]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)/],
  ['p', /^[A-Za-z_][A-Za-z0-9_:]*/]
];

HL_RULES.php = [
  ['c', /^\/\/[^\n]*|^#[^\n]*|^\/\*[\s\S]*?\*\//],
  ['s', /^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)*'/],
  ['v', /^\$[A-Za-z_][A-Za-z0-9_]*/],
  // <?php は「? が < の数量指定」にならないようエスケープする
  ['k', /^<\?php\b|^\?>/i],
  ['k', /^(?:abstract|and|array|as|break|callable|case|catch|class|clone|const|continue|declare|default|do|echo|else|elseif|empty|endforeach|enddeclare|endfor|endforeach|endif|endswitch|endwhile|enum|extends|final|finally|fn|for|foreach|function|global|goto|if|implements|include|include_once|instanceof|insteadof|interface|isset|list|match|namespace|new|or|print|private|protected|public|readonly|require|require_once|return|static|switch|throw|trait|try|unset|use|var|while|xor|yield|true|false|null|self|parent|this)\b/i],
  ['v', /^(?:int|float|string|bool|iterable|object|mixed|void|never|number)\b/i],
  ['n', /^(?:0[xX][0-9a-fA-F]+|0[bB][01]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)/],
  ['p', /^[A-Za-z_][A-Za-z0-9_]*/]
];

HL_RULES.cobol = [
  // 行頭 * は乗算の * と区別できないので、自由形の *> の方だけコメント扱いにする
  ['c', /^\*>[^\n]*|^\/\*[\s\S]*?\*\//],
  ['s', /^"(?:[^"\\]|\\.)*"|^'(?:[^'\\]|\\.)*'/],
  // レベル番号（01 / 77 / 88 など）
  ['n', /^\d{1,2}(?=\s)/],
  // COBOL は単語にハイphen を含む（DISPLAY-AREA など）ので \b ではなく
  // 「次が単語文字なら却下」で区切る（END-IF のような語は自分でハイphen を持つ）
  ['k', /^(?:IDENTIFICATION|ENVIRONMENT|CONFIGURATION|DATA|PROCEDURE|DIVISION|PROGRAM-ID|AUTHOR|INSTALLATION|DATE-WRITTEN|DATE-COMPILED|SECURITY|REMARKS|SECTION|SOURCE-COMPUTER|OBJECT-COMPUTER|SPECIAL-NAMES|REPOSITORY|WORKING-STORAGE|LOCAL-STORAGE|LINKAGE|FILE-CONTROL|I-O-CONTROL|INPUT-OUTPUT|ORGANIZATION|SEQUENTIAL|INDEXED|RELATIVE|ACCESS|RECORD-KEY|ALTERNATE|RECORD|PASSWORD|ASSIGN|DISK|TAPE|PRINTER|RECORDING|USAGE|PICTURE|PIC|VALUE|OCCURS|DEPENDING|INDEX|ASCENDING|DESCENDING|FILLER|SIGN|LEADING|TRAILING|SEPARATE|CHARACTER|ZERO|ZEROS|ZEROFILL|JUSTIFIED|SYNCHRONIZED|COMP|COMPUTATIONAL|BINARY|PACKED-DECIMAL|DISPLAY|PERFORM|UNTIL|VARYING|THROUGH|GIVING|COMPUTE|ADD|SUBTRACT|MULTIPLY|DIVIDE|REMAINDER|MOVE|TO|DISPLAY|ACCEPT|STRING|UNSTRING|DELIMITED|INSPECT|TALLYING|CONVERTING|REPLACING|IF|THEN|ELSE|END-IF|EVALUATE|END-EVALUATE|WHEN|OTHER|CALL|USING|RETURNING|RETURN-CODE|GOBACK|EXIT|STOP|RUN|ENTRY|END-CALL|OPEN|EXTEND|CLOSE|READ|REWRITE|DELETE|WRITE|START|EQUAL|GREATER|LESS|THAN|HIGH-VALUE|LOW-VALUE|QUOTE|QUOTES|SPACE|SPACES|FUNCTION|LENGTH)(?![-0-9A-Za-z_])/i],
  ['k', /^(?:IS|ARE|OF|IN|BY|FROM|ON|ALL|NOT|AND|OR|TRUE|FALSE|NULL|ANY|INTO|WITH|AS|END|SET)(?![-0-9A-Za-z_])/i],
  ['n', /^[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/],
  ['p', /^[A-Za-z][A-Za-z0-9-]*/]
];

HL_RULES.vb = [
  // Visual Basic / VBA / VB.NET / VBScript 共通（大文字小文字は無関係）
  // 文字列は " のみ。' は文字列に使わないので、' から行末まではコメントで安全
  ['c', /^'[^\n]*|^REM\b[^\n]*/i],
  ['s', /^"(?:[^"]|"")*"/],
  // 日付リテラル #2026-12-12# など
  ['n', /^#[0-9]{1,4}[-\/][0-9]{1,2}[-\/][0-9]{1,4}#|^#[0-9]/],
  ['v', /^(?:MsgBox|InputBox|CreateObject|GetObject|WScript|Err|Application|Workbook|Worksheet|Cells|Range|ActiveSheet|ThisWorkbook|Console|Math|DateTime|Now|Today|Format|CStr|CLng|CDbl|CInt|CDate|Len|Left|Right|Mid|Trim|UCase|LCase|Replace|Split|Join|InStr|IsNumeric|IsEmpty|IsNull|IsObject)\b/i],
  ['k', /^(?:Option|Explicit|Strict|Const|Dim|ReDim|Static|Private|Public|Friend|Protected|Module|Class|Interface|Structure|Enum|Sub|Function|Property|Get|Let|Set|End|Exit|Then|ElseIf|Else|If|Select|Case|For|Each|In|Next|To|Step|Do|While|Wend|Loop|Until|With|Try|Catch|Finally|Throw|Resume|GoTo|On|Error|Return|ByVal|ByRef|ParamArray|Optional|Overrides|Overloads|Overridable|MustInherit|MustOverride|Inherits|Implements|Namespace|Imports|Using|Await|Async|Yield|Declare|Alias|Lib|AddressOf|AddHandler|RemoveHandler|RaiseEvent|WithEvents|Call|Of|As|Is|IsNot|Like|AndAlso|OrElse|And|Or|Not|Xor|Imp|Mod|New|Nothing|Null|True|False|Me|MyBase|MyClass|Collection|Dictionary|Integer|Long|Short|Byte|SByte|UInteger|ULong|Double|Single|Decimal|Boolean|Char|String|Object|Date|Variant)\b/i],
  ['n', /^(?:&[hH][0-9a-fA-F]+|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)/],
  ['p', /^[A-Za-z_][A-Za-z0-9_]*/]
];

/* SQL（DB 非依存の素の SQL。大文字小文字は区別しない）：
   コメント（2 連続ダッシュ・ブロック・MySQL の #）→ ドル引用（$tag$ … $tag$）→ 文字列と引用子 →
   組み込み関数 → 型とキーワード → バインド（:name / $1 / @name）→ 数値 → 素の名前。
   PL/SQL のような手続き構文は plsql 側が担当する。 */
HL_RULES.sql = [
  ['c', /^--[^\n]*|^\/\*[\s\S]*?\*\/|^#[^\n]*/],
  ['k', /^::/],
  ['s', /^\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$[\s\S]*?\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$/],
  ['s', /^'(?:[^']|'')*'/],
  ['v', /^"(?:[^"]|"")*"|^`[^`]*`/],
  ['v', /^(?:COUNT|SUM|AVG|MIN|MAX|COALESCE|NULLIF|IFNULL|ISNULL|CONCAT|CONCAT_WS|SUBSTRING|SUBSTR|LENGTH|CHAR_LENGTH|TRIM|BTRIM|LTRIM|RTRIM|UPPER|LOWER|LPAD|RPAD|SPLIT_PART|TRANSLATE|ROUND|FLOOR|CEIL|CEILING|ABS|MOD|POWER|SQRT|SIGN|GREATEST|LEAST|RANDOM|GEN_RANDOM_UUID|UUID_GENERATE_V4|NOW|CURRENT_DATE|CURRENT_TIME|CURRENT_TIMESTAMP|LOCALTIME|LOCALTIMESTAMP|DATE_TRUNC|DATE_PART|DATEDIFF|DATE_ADD|DATE_SUB|EXTRACT|TO_CHAR|TO_DATE|TO_NUMBER|TO_TIMESTAMP|FORMAT|CAST|CONVERT|ROW_NUMBER|RANK|DENSE_RANK|PERCENT_RANK|NTILE|LAG|LEAD|FIRST_VALUE|LAST_VALUE|NTH_VALUE|STRING_AGG|GROUP_CONCAT|LISTAGG|JSON_EXTRACT|JSONB_BUILD_OBJECT|ARRAY_AGG|BOOL_AND|BOOL_OR|EVERY|GENERATE_SERIES)\b/i],
  ['k', /^(?:SELECT|FROM|WHERE|INSERT|INTO|VALUES|UPDATE|SET|DELETE|CREATE|OR|REPLACE|ALTER|DROP|TRUNCATE|TABLE|VIEW|MATERIALIZED|INDEX|SCHEMA|DATABASE|SEQUENCE|TRIGGER|PROCEDURE|FUNCTION|MERGE|USING|ON|JOIN|LEFT|RIGHT|INNER|OUTER|FULL|NATURAL|CROSS|GROUP|BY|HAVING|ORDER|ASC|DESC|DISTINCT|UNION|INTERSECT|EXCEPT|ALL|LIMIT|OFFSET|FETCH|NEXT|FIRST|ROW|ROWS|RANGE|PRECEDING|FOLLOWING|UNBOUNDED|ONLY|PARTITION|OVER|WINDOW|WITHIN|FILTER|WITH|AS|AND|NOT|NULL|IS|IN|BETWEEN|LIKE|ILIKE|RLIKE|SIMILAR|TO|REGEXP|EXISTS|ANY|SOME|CASE|WHEN|THEN|ELSE|END|PRIMARY|KEY|FOREIGN|REFERENCES|UNIQUE|CHECK|CONSTRAINT|CASCADE|RESTRICT|IGNORE|CONFLICT|DO|NOTHING|RETURNING|BEGIN|COMMIT|ROLLBACK|TRANSACTION|SAVEPOINT|GRANT|REVOKE|ADD|COLUMN|IF|DEFAULT|LANGUAGE|STABLE|IMMUTABLE|VOLATILE|RETURNS|STRICT|AS|DECLARE|CALL|EXECUTE|TOP|GO|IDENTITY|AUTO_INCREMENT|WITHOUT|DATA|TEMP|TEMPORARY|STORED|VIRTUAL|GENERATED|ALWAYS|NULLS|LAST|INCLUDE|CONCURRENTLY|VACUUM|ANALYZE|EXPLAIN|ANALYSE|SHOW|DESCRIBE|USE|ENGINE|COMMENT)\b/i],
  ['k', /^(?:INT|INTEGER|BIGINT|SMALLINT|TINYINT|MEDIUMINT|INT2|INT4|INT8|SERIAL|BIGSERIAL|SMALLSERIAL|DECIMAL|NUMERIC|FLOAT|DOUBLE|PRECISION|REAL|FLOAT4|FLOAT8|BOOLEAN|BOOL|BIT|CHAR|VARCHAR|CHARACTER|VARYING|TEXT|TINYTEXT|CLOB|BLOB|BYTEA|BINARY|VARBINARY|DATE|TIME|TIMESTAMP|TIMESTAMPTZ|DATETIME|INTERVAL|YEAR|UUID|JSON|JSONB|XML|ARRAY|ENUM|SET|MONEY|CIDR|INET|MACADDR|POINT|GEOMETRY|GEOGRAPHY|NUMRANGE|TSTZRANGE)\b/i],
  ['v', /^:[A-Za-z_][A-Za-z0-9_]*|^\$\d+|^@@?[A-Za-z_][A-Za-z0-9_]*/],
  ['n', /^[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?(?![A-Za-z0-9_.])/],
  ['p', /^[A-Za-z_][A-Za-z0-9_$#]*/]
];

HL_RULES.plsql = [
  ['c', /^--[^\n]*|^\/\*[\s\S]*?\*\//],
  // Oracle は ' が文字列、" は区切り識別子
  ['s', /^'(?:[^']|'')*'|^"(?:[^"]|"")*"/],
  ['v', /^(?:DBMS_OUTPUT|DBMS_LOB|DBMS_SQL|DBMS_RANDOM|UTL_FILE|UTL_HTTP|STANDARD|SQL|USER|DUAL)\b/i],
  // SQL の組み込み関数（DBMS_ 系と同じ色にした方が読みやすい）
  ['v', /^(?:COUNT|SUM|AVG|MIN|MAX|LENGTH|SUBSTR|INSTR|TRIM|LTRIM|RTRIM|NVL|NVL2|COALESCE|TO_CHAR|TO_NUMBER|TO_DATE|TO_TIMESTAMP|SYSDATE|SYSTIMESTAMP|LOWER|UPPER|SUBSTRB|LPAD|RPAD|ABS|ROUND|TRUNC|MOD|GREATEST|LEAST|ADD_MONTHS|MONTHS_BETWEEN)\b/i],
  // %TYPE / %ROWTYPE / SQL%ROWCOUNT など
  ['k', /^%[A-Za-z_]+/i],
  ['k', /^(?:SELECT|FROM|WHERE|INSERT|INTO|VALUES|UPDATE|SET|DELETE|CREATE|OR|REPLACE|ALTER|DROP|TRUNCATE|MERGE|USING|ON|JOIN|LEFT|RIGHT|INNER|OUTER|FULL|CROSS|GROUP|BY|HAVING|ORDER|ASC|DESC|DISTINCT|UNION|ALL|MINUS|INTERSECT|CONNECT|START|PRIOR|LEVEL|ROWNUM|PROCEDURE|FUNCTION|PACKAGE|BODY|DECLARE|BEGIN|END|EXCEPTION|WHEN|OTHERS|RAISE|RAISE_APPLICATION_ERROR|IF|THEN|ELSIF|ELSE|CASE|LOOP|FOR|WHILE|EXIT|CONTINUE|RETURN|IS|AS|IN|OUT|NOCOPY|INOUT|CONSTANT|DEFAULT|CURSOR|OPEN|FETCH|CLOSE|BULK|COLLECT|LIMIT|FORALL|TYPE|TABLE|RECORD|INDEX|OF|PRAGMA|AUTONOMOUS_TRANSACTION|SERIALLY_REUSABLE|COMMIT|ROLLBACK|SAVEPOINT|TO|GRANT|REVOKE|EXECUTE|CALL|DETERMINISTIC|RESULT_CACHE|IMMUTABLE|PIPELINED|NUMBER|NUMERIC|VARCHAR2|VARCHAR|CHAR|NCHAR|NVARCHAR2|DATE|TIMESTAMP|CLOB|BLOB|BFILE|RAW|BOOLEAN|BINARY_INTEGER|PLS_INTEGER|SIMPLE_INTEGER|INTEGER|SMALLINT|FLOAT|REAL|SYS_REFCURSOR|ROWCOUNT|FOUND|NOTFOUND|ISOPEN|NULL|TRUE|FALSE)\b/i],
  ['n', /^[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/],
  ['p', /^[A-Za-z_][A-Za-z0-9_$#]*/]
];

/* フェンスに書かれやすい別名 */
HL_RULES.ts = HL_RULES.typescript;
HL_RULES.tsx = HL_RULES.typescript;
HL_RULES.js = HL_RULES.javascript;
HL_RULES.jsx = HL_RULES.javascript;
HL_RULES['c#'] = HL_RULES.csharp;
HL_RULES.cs = HL_RULES.csharp;
HL_RULES.pas = HL_RULES.pascal;
HL_RULES.delphi = HL_RULES.pascal;
HL_RULES.rb = HL_RULES.ruby;
HL_RULES.pl = HL_RULES.perl;
HL_RULES.cob = HL_RULES.cobol;
HL_RULES.vbscript = HL_RULES.vb;
HL_RULES.vbs = HL_RULES.vb;
HL_RULES.vba = HL_RULES.vb;
HL_RULES.vbnet = HL_RULES.vb;
HL_RULES.basic = HL_RULES.vb;
HL_RULES.mysql = HL_RULES.sql;
HL_RULES.mariadb = HL_RULES.sql;
HL_RULES.postgres = HL_RULES.sql;
HL_RULES.postgresql = HL_RULES.sql;
HL_RULES.psql = HL_RULES.sql;
HL_RULES.sqlite = HL_RULES.sql;
HL_RULES.tsql = HL_RULES.sql;
HL_RULES.mssql = HL_RULES.sql;
HL_RULES.pls = HL_RULES.plsql;
HL_RULES.oracle = HL_RULES.plsql;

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

/* XML / HTML：コメント → CDATA・宣言 → タグ名 → 属性名 → 属性値 → 実体 → 閉じ括弧 の順で当てる。
   属性値は < を含まない前提で拾う（コードブロック内の XML / HTML では十分）。
   1 文字ずつ進むので、タグの間のテキストはそのまま素通しになる。 */
HL_RULES.xml = [
  ['c', /^<!--[\s\S]*?-->/],
  ['k', /^<!\[CDATA\[[\s\S]*?\]\]>|^<\?[\s\S]*?\?>|^<!DOCTYPE[^>]*>/i],
  ['k', /^<\/?[A-Za-z][A-Za-z0-9_:.-]*/],
  ['v', /^[A-Za-z_:][A-Za-z0-9_:.-]*(?=\s*=\s*["'])/],
  ['s', /^"[^"<>]*"|^'[^'<>]*'/],
  ['n', /^&(?:#[0-9]+|#[xX][0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]*);/],
  ['k', /^\/?>/]
];

/* Rust：コメント → 属性（#[…], #![…]）→ 文字列（raw / char）→ ライフタイム → マクロ →
   数値 → 型 → キーワード → 素の識別子。char（'a'）をライフタイム（'a）より先に当てる。 */
HL_RULES.rust = [
  ['c', /^\/\/[^\n]*|^\/\*[\s\S]*?\*\//],
  ['v', /^#!?\[[^\]]*\]/],
  ['s', /^r#"[\s\S]*?"#|^r"[\s\S]*?"|^b?"(?:[^"\\\n]|\\.)*"/],
  ['s', /^b?'(?:\\.|[^'\\\n])'/],
  ['v', /^'(?:static|_)(?![A-Za-z0-9_])|^'[A-Za-z_][A-Za-z0-9_]*/],
  ['v', /^[a-z_][a-z0-9_]*!(?![=])/],
  ['n', /^(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|\d[\d_]*(?:\.[\d_]+)?(?:[eE][+-]?\d+)?)[a-zA-Z0-9_]*/],
  ['v', /^(?:[iu](?:8|16|32|64|128|size)|f32|f64|bool|char|str|String|Self|self|super|crate|Vec|Option|Some|None|Ok|Err|Result|Box|Rc|Arc|Cell|RefCell|HashMap|HashSet|BTreeMap|Cow|Iterator|Into|From|Default|Error|Display|Debug|Clone|Send|Sync|Future)\b/],
  ['k', /^(?:as|async|await|break|const|continue|dyn|else|enum|extern|false|fn|for|if|impl|in|let|loop|match|mod|move|mut|pub|ref|return|static|struct|trait|true|type|union|unsafe|use|where|while)\b/],
  ['p', /^[A-Za-z_][A-Za-z0-9_]*/]
];


/* Kotlin：コメント → 文字列（raw / 補間）→ アノテーション → 型 → 標準ライブラリ →
   キーワード → 数値 → 素の識別子。`::class` や `String::format` の `::` は素通し。 */
HL_RULES.kotlin = [
  ['c', /^\/\/[^\n]*|^\/\*[\s\S]*?\*\//],
  ['s', /^"{3}[\s\S]*?"{3}|^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)*'/],
  ['v', /^@[A-Za-z_][A-Za-z0-9_]*/],
  ['v', /^(?:String|Int|Long|Short|Byte|Float|Double|Boolean|Char|UInt|ULong|List|MutableList|Map|MutableMap|Set|MutableSet|Array|IntArray|ArrayList|Pair|Triple|Unit|Any|Nothing|Comparable|Iterable|Sequence|Result|Exception|Throwable)\b/],
  ['v', /^(?:println|print|listOf|mutableListOf|mapOf|setOf|arrayListOf|hashMapOf|arrayOf|require|requireNotNull|check|assert|lazy|also|apply|let|run|with|takeIf|filter|map|flatMap|forEach|reduce|sumOf|sortedBy|groupBy|distinctBy|toString|toCharArray|format)\b/],
  ['k', /^(?:package|import|fun|val|var|class|object|interface|enum|annotation|data|sealed|abstract|open|final|override|companion|init|constructor|this|super|if|else|when|for|while|do|in|out|break|continue|return|try|catch|finally|throw|is|as|vararg|typealias|operator|infix|inline|external|tailrec|suspend|private|protected|public|internal|const|lateinit|by|get|set|null|true|false|it)\b/],
  ['n', /^(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?[LFluUfFdD]?)(?![A-Za-z0-9_.])/],
  ['p', /^::[A-Za-z_][A-Za-z0-9_]*/],
  ['p', /^[A-Za-z_][A-Za-z0-9_]*/]
];


/* Haskell：LANGUAGE pragma → コメント（`--` と `{-- -}`）→ 文字列・char → 型・組み込み関数 →
   キーワード → 数値 → 素の識別子。`::` `->` `=>` は識別子に混ぜない（素通し）。 */
HL_RULES.haskell = [
  ['k', /^\{-#[\s\S]*?#-\}/],
  ['c', /^--[^\n]*|^\{-(?:[^-]|-[^}])*-\}/],
  ['s', /^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)*'/],
  ['v', /^(?:Int|Integer|Float|Double|Rational|Bool|Char|String|Text|ByteString|Maybe|Either|Order|IO|Num|Show|Read|Eq|Ord|Enum|Bounded|Functor|Applicative|Monad|Semigroup)\b/],
  ['v', /^(?:map|mapM|mapM_|filter|concat|concatMap|foldl|foldr|head|tail|init|last|null|length|reverse|take|drop|span|break|elem|notElem|all|any|zip|zipWith|unzip|lookup|sum|product|sequence|forM|forM_|putStrLn|putStr|print|getLine|getContents|interact|show|read|readLn|error|undefined|seq|until|iterate|repeat|cycle|id|const|curry|uncurry|pure|return|when|unless|fromIntegral|round|floor|ceiling|abs|signum|mod|maxBound|minBound)\b/],
  ['v', /^[A-Z][A-Za-z0-9_']*/],
  ['k', /^(?:case|of|then|else|do|let|in|where|if|class|instance|deriving|newtype|data|type|module|import|export|qualified|hiding|as|forall|infix|infixl|infixr|default|rec)\b/],
  ['n', /^(?:0[xX][0-9a-fA-F]+|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)(?![A-Za-z0-9_.])/],
  ['p', /^[A-Za-z][A-Za-z0-9_']*|^[A-Z][A-Za-z0-9_']*/]
];

/* R：コメント → 文字列 → 代入と波線 → 組み込み → キーワード・定数 → 数値 → 識別子（点付き可）。 */
HL_RULES.r = [
  ['c', /^#[^\n]*/],
  ['s', /^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)*'/],
  ['k', /^<<-|^<-|^->>?|^~(?![A-Za-z])/],
  ['v', /^(?:list\.files|list\.fonts|file\.info|file\.path|dir\.create|c|list|vector|array|matrix|data\.frame|factor|tibble|print|cat|message|paste|paste0|sprintf|format|seq|seq_len|seq_along|rep|nrow|ncol|length|names|dim|head|tail|subset|merge|split|order|sort|unique|table|mean|median|sd|var|quantile|summary|apply|lapply|sapply|vapply|tapply|do\.call|grep|grepl|sub|gsub|regmatches|file\.exists|read\.csv|write\.csv|library|require|source|install\.packages|setwd|ggplot|geom_point|geom_line|labs|theme_minimal)\b/],
  ['k', /^(?:function|if|else|repeat|while|for|in|break|next|return|invisible|local|TRUE|FALSE|NULL|NA|NaN|Inf|NA_character_|NA_real_|NA_integer_|NA_logical_|T|F)\b/],
  ['n', /^(?:0[xX][0-9a-fA-F]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?[iL]?)(?![A-Za-z0-9_.])/],
  ['p', /^[A-Za-z.][A-Za-z0-9._]*/]
];

/* Zig：コメント → 文字列（プレフィックス付きも含む）・char → @組み込み → 型 →
   キーワード → 数値（0x / 0b / 0o とアンダースコア付き）→ 素の識別子。 */
HL_RULES.zig = [
  ['c', /^\/\/[^\n]*/],
  ['s', /^"(?:[^"\\\n]|\\.)*"|^[a-z]"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)*'/],
  ['v', /^@[A-Za-z_][A-Za-z0-9_]*/],
  ['v', /^(?:u8|u16|u32|u64|u128|i8|i16|i32|i64|i128|f16|f32|f64|bool|void|usize|isize|comptime_int|comptime_float|c_char|c_int|c_void|anyerror|anyframe|type|error)\b/],
  ['k', /^(?:const|var|fn|struct|enum|union|opaque|switch|case|default|if|else|while|for|break|continue|return|defer|errdefer|try|catch|orelse|and|or|not|null|true|false|undefined|asm|linksection|extern|export|pub|use|comptime|callconv|noalias|align|packed|inline|noinline|volatile|test|async|await|suspend|addrspace)\b/],
  ['n', /^(?:0[xX][0-9a-fA-F_]+|0[oO][0-7_]+|0[bB][01_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)(?![A-Za-z0-9_.])/],
  ['p', /^[A-Za-z_][A-Za-z0-9_]*/]
];


/* Lisp：ブロックコメント（#| |#）・行コメント（;）→ 文字列・char（#\a）→ earmark（*dir*）→
   定数 t / nil → &option 系 → special operator → 組み込み関数 → 基数付き数値（#x #o #b と比 3/4）→
   素の記号。`#'` や `,` `,@` は接頭記号なので規則の外（そのまま素通し）。 */
HL_RULES.lisp = [
  ['c', /^#\|[\s\S]*?\|#|^#;|^;+[^\n]*/],
  ['s', /^"(?:[^"\\\n]|\\.)*"|^#\\[A-Za-z][A-Za-z0-9_-]*|^#\\\S/],
  ['v', /^\*[A-Za-z][A-Za-z0-9_.-]*\*/],
  ['k', /^(?:t|nil)(?![A-Za-z0-9_:.-])/],
  ['k', /^&[A-Za-z][A-Za-z0-9_-]*/],
  ['k', /^(?:defun|defmacro|defparameter|defvar|defconstant|defgeneric|defmethod|defclass|deftype|defstruct|define-condition|define-modify-macro|define-setf-expander|defsetf|defpackage|in-package|intern|unintern|import|export|shadow|defcustom|defgroup|defface|define-minor-mode|define-derived-mode|define-skeleton|autoload|interactive|let\*?|flet|labels|macrolet|symbol-macrolet|lambda|if|when|unless|cond|case|dotimes|dolist|loop|return-from|return|block|tagbody|go|catch|throw|unwind-protect|progn|the|declare|psetq|setq|multiple-value-bind|multiple-value-call|inline|special|ftype)(?![A-Za-z0-9_-])/],
  ['v', /^(?:car|cdr|cons|consp|null|list|listp|append|nconc|nth|first|second|third|rest|last|butlast|length|reverse|sort|merge|remove-if-not|remove-if|remove-duplicates|remove|member|assq|assoc|elt|make-list|make-string|make-array|vector|vectorp|string|stringp|string=|string<|numberp|integerp|floatp|symbolp|atom|keywordp|plusp|minusp|zerop|evenp|oddp|identity|complement|not|and|or|mapcar|mapc|maplist|reduce|position-if|position|count|substitute|union|intersection|set-difference|hash-table-p|gethash|puthash|remhash|princ|prin1-to-string|prin1|write-line|write-to-string|write|terpri|format|read-char|read-line|read-from-string|read|eval|apply|funcall|directory|delete-file|file-exists-p|expand-file-name|namestring|concat|concatn|string-append|substring|subseq|fill|pushnew|push|pop|incf|decf|rotatef|gensym|symbol-name|symbol-value|symbol-function|boundp|fboundp|type-of|ignore-errors|handler-case|handler-bind|values|error|warn)(?![A-Za-z0-9_-])/],
  ['v', /^(?:[+*-]|[=<>]|\/)(?=[\s(])/],
  ['v', /^1[+-](?=[\s(])/],
  ['n', /^(?:#[xXbBoO][0-9a-fA-F]+|[-+]?\d+\/\d+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eEdDfF][+-]?\d+)?)(?![A-Za-z0-9_.])/],
  ['p', /^[A-Za-z_][A-Za-z0-9_.:<>?!+*=-]*/]
];

/* Fortran（自由形式・大文字小文字は区別しないので規則に i を付ける）：
   コメント → プリプロセッサ → 文字列（'' と ""）→ 論理演算子（.true. / .and. …）→
   組み込み関数 → 型とキーワード → 数値（1.0d0 / 1_000 / 1.0_dp）→ 素の名前。 */
HL_RULES.fortran = [
  ['c', /^![^\n]*/],
  ['k', /^#[A-Za-z_][A-Za-z0-9_]*/],
  ['s', /^'(?:[^'\n]|'')*'|^"(?:[^"\n]|"")*"/],
  ['k', /^\.(?:true|false|and|or|not|eqv|neqv|eq|ne|lt|le|gt|ge)\./i],
  ['v', /^(?:abs|aint|anint|ceiling|floor|mod|modulo|sign|exp|log|log10|sqrt|sin|cos|tan|asin|acos|atan|atan2|sinh|cosh|tanh|max|min|maxloc|minloc|maxval|minval|sum|product|dot_product|matmul|transpose|reshape|spread|pack|unpack|merge|size|shape|lbound|ubound|len|len_trim|trim|adjustl|adjustr|index|scan|verify|repeat|ichar|char|transfer|move_alloc|allocated|associated|present|kind|selected_int_kind|selected_real_kind|random_number|random_seed|system_clock|cpu_time|date_and_time|command_argument_count|ishft|iand|ior|ieor|btest|count|any|all)\b/i],
  ['k', /^(?:program|subroutine|function|module|submodule|procedure|interface|abstract|extends|type|end|use|only|import|implicit|none|private|public|protected|integer|real|double\s+precision|complex|character|logical|class|dimension|intent|inout|allocatable|pointer|target|optional|value|parameter|save|result|contains|recursive|pure|impure|elemental|if|then|else|elseif|endif|do|while|cycle|exit|return|stop|select|case|default|where|forall|associate|block|critical|allocate|deallocate|nullify|write|print|read|open|close|inquire|format|call|namelist|equivalence|common|data|entry|external|intrinsic|sequence|pass|deferred|final|generic|operator|assignment|bind|len|kind|goto|continue)\b/i],
  ['n', /^(?:\d[\d_]*(?:\.\d[\d_]*)?(?:[dDeE][+-]?\d+)?(?:_[A-Za-z][A-Za-z0-9_]*)?|\.\d[\d_]*(?:[dDeE][+-]?\d+)?)(?![A-Za-z0-9_.])/],
  ['p', /^[A-Za-z_][A-Za-z0-9_]*/]
];

/* Makefile：コメント → 指示文 → 変数（代入名と参照）→ ターゲット → 文字列 → 数値。
   ターゲット行は「コロンの前に空白が有らない」ものだけ（`echo a: b` を誤爆させない）。
   実行行（Tab 始まり）の中のシェルコマンドは塗らない。 */
HL_RULES.makefile = [
  ['c', /^#[^\n]*/],
  ['k', /^(?:ifeq|ifneq|ifdef|ifndef|else|endif|define|endef|export|unexport|override|vpath|undefine|-?include)\b/],
  ['v', /^[A-Za-z_][A-Za-z0-9_-]*(?=\s*[:?+]?=)/],
  ['v', /^\$\([^)]*\)|^\$\{[^}]*\}|^\$[>@^<%*?!]/],
  ['k', /^[A-Za-z0-9_.$%()\/-]+(?=:(?!=))/],
  ['s', /^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)*'/],
  // `-Wall` / `-O2` などのフラグはここで素通し（でないと `O2` の数字だけ色が付く）
  ['p', /^-[A-Za-z0-9_.+]+/],
  // 直後に語の続き（文字・アンダースコア・ドット）が続く数は塗らない。
  // でないと `PROG = md2html$(EXE)` の `2html` が数値規則に拾われる
  ['n', /^(?:0[xX][0-9a-fA-F]+|\d+(?:\.\d+)?)(?![A-Za-z0-9_.])/]
];

/* Scala：コメント（2 斜線・ブロックコメント・Scaladoc）→ 文字列（3 重クォートと補間 `s"…"` を先に）→ char →
   アノテーション → 型 → 組み込み（コレクション操作）→ キーワード（Scala 3 の `given` /
   `extension` / `enum` も）→ 数値（16 進・アンダースコア・L/F/D サフィックス）→ 素の識別子。
   記号演算子（`=>` `<-` `::` `++` `<:`）や `_` は規則の外＝そのまま素通し。
   Scala のブロックコメントはネストする方言だが、ここでは他言語と同じく
   「最初の終端で閉じる」で揃えている（実務のフェンスではほぼ使われない）。 */
HL_RULES.scala = [
  ['c', /^\/\/[^\n]*|^\/\*[\s\S]*?\*\//],
  ['s', /^"""[\s\S]*?"""/],
  ['s', /^(?:s|f|raw)"(?:[^"\\]|\\.)*"/],
  ['s', /^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)*'/],
  ['v', /^@[A-Za-z_][A-Za-z0-9_]*/],
  ['v', /^(?:Int|Long|Short|Byte|Float|Double|Boolean|Char|Unit|String|Any|AnyRef|AnyVal|Nothing|Symbol|List|Nil|Seq|LinearSeq|IndexedSeq|Vector|Array|Set|SortedSet|Map|SortedMap|HashMap|Tuple[1-6]|Option|Some|None|Either|Left|Right|Try|Success|Failure|Future|Promise|Iterable|Iterator|Stream|LazyList|Function[0-9]|PartialFunction|BigDecimal|BigInt|Exception|Throwable|Ordering|Order|Comparable)\b/],
  ['v', /^(?:println|print|printf|readLine|readInt|toString|toInt|toLong|toDouble|toChar|toUpperCase|toLowerCase|toList|toSeq|toVector|toSet|toMap|toArray|mkString|map|flatMap|filter|filterNot|withFilter|foreach|reduce|reduceLeft|foldLeft|foldRight|scanLeft|aggregate|sum|product|take|takeWhile|drop|dropWhile|slice|zip|unzip|sorted|sortBy|sortWith|groupBy|partition|collect|collectFirst|exists|forall|find|count|head|headOption|tail|init|last|lastOption|isEmpty|nonEmpty|size|length|apply|updated|getOrElse|orElse|isDefined|flatten|distinct|reverse|await|result|success|failure|recover|andThen)\b/],
  ['k', /^(?:package|import|export|class|trait|object|case|extends|with|new|def|val|var|lazy|if|else|while|do|for|in|until|yield|match|return|try|catch|finally|throw|sealed|abstract|final|override|implicit|private|protected|local|this|super|null|true|false|type|forSome|given|using|extension|enum|derives|inline|opaque|infix|open|then|end)\b/],
  ['n', /^(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?[LlFfDd]?)(?![A-Za-z0-9_.])/],
  ['p', /^[A-Za-z_][A-Za-z0-9_]*/]
];

/* Swift：コメント（2 斜線・ブロック）→ 文字列（複数行の 3 重クォートと補間 `\( … )` を先に）→ char →
   アトリビュート（`@objc` / `@IBOutlet` / `@available`）→ 型（Swift 標準と Foundation / UIKit の常见名）→
   組み込み（`print` とコレクション操作）→ キーワード（`guard` / `defer` / `async` / `await` / `some` など）→
   `#available` のようなコンパイラディレクティブ → 数値（16 進・8 進・2 進・アンダースコア・指数）。
   演算子（`?.` `??` `..<` `->` `<-`）と `_` は規則の外＝そのまま素通し。
   Swift のブロックコメントはネストするが、ここでは他言語と同じく最初の終端で閉じる。 */
HL_RULES.swift = [
  ['c', /^\/\/[^\n]*|^\/\*[\s\S]*?\*\//],
  ['s', /^"""[\s\S]*?"""/],
  ['s', /^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)'/],
  ['v', /^@[A-Za-z_][A-Za-z0-9_]*/],
  ['v', /^#(?:available|compilerDirective|selector|objc|keyPath|warn|error|file|line|function|filePath|available)\b/],
  ['v', /^(?:Int|Int8|Int16|Int32|Int64|UInt|UInt8|UInt16|UInt32|UInt64|Double|Float|CGFloat|Bool|String|Character|Substring|Array|Dictionary|Set|Optional|Any|AnyObject|Void|Never|Tuple|Data|Date|URL|UUID|Notification|NotificationCenter|NSObject|NSString|NSArray|NSDictionary|NSError|ViewController|UIViewController|UIView|UILabel|UIButton|UITextField|UITableView|UICollectionView|SwiftUI|View|ObservableObject|Published|State|Binding|Environment|Result|Error|Comparable|Equatable|Hashable|Codable|Encodable|Decodable|Identifiable|Sequence|Collection|IteratorProtocol|OptionalProtocol)\b/],
  ['v', /^(?:print|debugPrint|dump|map|flatMap|compactMap|filter|reduce|sorted|reversed|prefix|suffix|dropFirst|dropLast|first|last|contains|joined|enumerated|forEach|append|insert|remove|removeAll|formUnion|sortedByCount|count|isEmpty|appendInterpolation|decode|encode)\b/],
  ['k', /^(?:associatedtype|class|deinit|enum|extension|fileprivate|func|import|init|inout|internal|let|open|operator|private|precedencegroup|protocol|public|rethrows|static|struct|subscript|typealias|var|break|case|catch|continue|default|defer|do|else|fallthrough|for|guard|if|in|repeat|return|switch|where|while|as|Any|false|is|nil|self|Self|super|throw|throws|try|catch|async|await|some|any|lazy|weak|unowned|final|override|mutating|nonmutating|convenience|required|dynamic|willSet|didSet|get|set|init|deref|isolated|nonisolated|package|macro|consume|copy|yield|then)\b/],
  ['n', /^(?:0[xX][0-9a-fA-F_]+|0[oO][0-7_]+|0[bB][01_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?)\b/]
];

/* YAML：コメント（#）→ 文書区切り（---）→ アンカー・エイリアス・タグ（&x *x !!str）→
   キー（行頭の `name:` とクォート付きキー。`http://` のように値の中のコロンは取らない）→
   文字列 → 真偽と null → 数値（16 進・指数・Duration 風のサフィックス）→ 素の語。
   ブロックスカラー（`|` と `>`）の中の本文はそのまま（色を付けると読みにくくなる）。 */
HL_RULES.yaml = [
  ['c', /^#[^\n]*/],
  ['k', /^---+|^\.\.\.+/],
  ['v', /^&[A-Za-z0-9_.-]+|^\*[A-Za-z0-9_.-]+|^!!?[A-Za-z_][A-Za-z0-9_.-]*/],
  ['k', /^"[^"\n]*"(?=\s*:)|^'[^'\n]*'(?=\s*:)/],
  ['k', /^[A-Za-z_$][A-Za-z0-9_.$-]*(?=\s*:(?:\s|$))/],
  ['s', /^"(?:[^"\\\n]|\\.)*"|^'[^'\n]*'|^`[^`\n]*`/],
  ['v', /^(?:true|True|TRUE|false|False|FALSE|null|Null|NULL|~)\b/],
  ['n', /^(?:0[xX][0-9a-fA-F]+|[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)(?![A-Za-z0-9_.-])/],
  ['p', /^[A-Za-z_][A-Za-z0-9_.$-]*/]
];

/* diff（ unified / git の patch ）：1 行をまとめて塗る。
   行頭が + の行＝追加（文字列色）、- の行＝削除（変数色）、@@ … @@ のハンクヘッダ、
   diff / index / --- / +++ のファイルヘッダ、残りは文脈行。
   行頭以外に + や - が来ても触らない（1 行ずつ進めるので位置は必ず行頭になる）。 */
HL_RULES.diff = [
  ['k', /^@@[^\n]*\n?/],
  ['k', /^(?:diff --git |index [0-9a-f]{6,}|new file mode|deleted file mode|old mode|new mode|similarity index|rename from |rename to |copy from |copy to )[^\n]*\n?/],
  ['k', /^(?:---|\+\+\+)[^\n]*\n/],
  ['s', /^\+[^\n]*\n?/],
  ['v', /^-[^\n]*\n?/],
  ['c', /^![^\n]*\n?/],
  ['p', /^[^\n]*\n?/]
];

/* Lua：コメント（2 斜線と --[[ ]] のブロック）→ 文字列（ダブル／シングルと [[ ]]）→
   組み込み（print / pairs / require / table.insert / string.format など）→
   キーワード（function / end / then / elseif / until / local / nil / self …）→
   数値（16 進・指数・16 進小数）→ 素の識別子。 */
HL_RULES.lua = [
  ['c', /^--[[[\s\S]*?--\]|^--[^\n]*/],
  ['s', /^\[\[[\s\S]*?\]\]|^"(?:[^"\\\n]|\\.)*"|^'(?:[^'\\\n]|\\.)'/],
  ['v', /^(?:print|printf|type|tostring|tonumber|error|assert|pcall|xpcall|select|unpack|rawget|rawset|rawequal|rawlen|setmetatable|getmetatable|require|pairs|ipairs|next|open|close|read|write|lines|gsub|gsubn|match|find|rep|format|upper|lower|sub|byte|char|len|insert|remove|concat|sort|pack|unpackn|string|table|math|io|os|coroutine|bit|utf8|bit32)\b/],
  ['k', /^(?:function|end|if|then|elseif|else|for|in|do|while|repeat|until|return|break|goto|local|and|or|not|nil|true|false|self)\b/],
  ['n', /^(?:0[xX][0-9a-fA-F]+(?:\.[0-9a-fA-F]*)?(?:[pP][-+]?\d+)?|\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)/]
];

/* フェンスに書かれやすい別名 */
HL_RULES.html = HL_RULES.xml;
HL_RULES.htm = HL_RULES.xml;
HL_RULES.xhtml = HL_RULES.xml;
HL_RULES.svg = HL_RULES.xml;
HL_RULES.rs = HL_RULES.rust;
HL_RULES.kt = HL_RULES.kotlin;
HL_RULES.hs = HL_RULES.haskell;
HL_RULES.rscript = HL_RULES.r;
HL_RULES.R = HL_RULES.r;
HL_RULES.cl = HL_RULES.lisp;
HL_RULES.elisp = HL_RULES.lisp;
HL_RULES.lsp = HL_RULES.lisp;
HL_RULES.f90 = HL_RULES.fortran;
HL_RULES.f95 = HL_RULES.fortran;
HL_RULES.f03 = HL_RULES.fortran;
HL_RULES['for'] = HL_RULES.fortran;
HL_RULES.make = HL_RULES.makefile;
HL_RULES.mk = HL_RULES.makefile;
HL_RULES.mak = HL_RULES.makefile;
HL_RULES.sc = HL_RULES.scala;
HL_RULES.sbt = HL_RULES.scala;

/* フェンスに書きがちだが規則本体が無い名前（既存規則の別名） */
HL_RULES.py = HL_RULES.python;
HL_RULES.python3 = HL_RULES.python;
HL_RULES.golang = HL_RULES.go;
HL_RULES.zsh = HL_RULES.bash;
HL_RULES.shell = HL_RULES.bash;
HL_RULES.psm1 = HL_RULES.powershell;
HL_RULES.psd1 = HL_RULES.powershell;
HL_RULES.jsonc = HL_RULES.json;
HL_RULES.yml = HL_RULES.yaml;
HL_RULES.patch = HL_RULES.diff;
HL_RULES.udiff = HL_RULES.diff;
