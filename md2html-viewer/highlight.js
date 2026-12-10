/* md2html-viewer / md2html の構文強調表示（bat / sh / json / ini / python）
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
  ]
};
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
