"""前端静态资源的守卫测试

前端没有 JS 测试框架，这里只守三件容易悄悄退化的事：

- 文件齐全；
- 零外链（离线可用，也不会把请求发给外部域名）；
- 脚本是经典 `<script src>`、按依赖顺序加载（`md.js` 先于 `app.js`）。

另外用 node 真跑一遍 `md.js`，守「模型输出里的 HTML 必须被转义」这条底线
（`app.js` 把渲染结果直接塞进 `innerHTML`，漏了转义就是可执行的 XSS）。
行为层面的其他验证靠计划里的人工清单。
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "src" / "web" / "static"


def test_static_files_present():
    for name in ("index.html", "styles.css", "md.js", "kline.js", "result.js", "app.js"):
        assert (STATIC / name).is_file(), name


def test_no_external_requests():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    css = (STATIC / "styles.css").read_text(encoding="utf-8")
    assert not re.search(r"""(?:src|href)\s*=\s*['"]https?://""", html)
    assert "http://" not in css and "https://" not in css and "@import" not in css


def test_index_local_references_exist():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    refs = re.findall(r"""(?:src|href)="([^"#]+)""", html)
    assert refs and all((STATIC / ref.rsplit("/", 1)[-1]).is_file() for ref in refs)


def test_scripts_are_classic_and_ordered():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert 'type="module"' not in html
    order = [name.rsplit("/", 1)[-1] for name in re.findall(r"""<script src="([^"]+)""", html)]
    assert order.index("md.js") < order.index("kline.js") < order.index("result.js") < order.index("app.js")


def test_index_has_csp():
    """XSS 的第二道防线：即使渲染层漏了转义，内联脚本也起不来。"""
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    match = re.search(
        r'''<meta http-equiv="Content-Security-Policy" content="([^"]+)"''', html
    )
    assert match, "index.html 缺少 CSP meta"
    policy = match.group(1)
    assert "default-src 'self'" in policy
    assert "script-src 'self'" in policy
    assert "connect-src 'self'" in policy


NODE_RENDER_SCRIPT = r"""
global.window = {};
var fs = require("fs");
eval(fs.readFileSync(process.argv[1], "utf8"));
var md = global.window.SA.md;
process.stdout.write(JSON.stringify({
  injected: md.render("<img src=x onerror=alert(1)>\n\n**加粗**"),
  table: md.render("| a | b |\n|---|---|\n| <script>x</script> | 1 |")
}));
"""


def test_markdown_renderer_escapes_html():
    """模型输出可以包含任意字符串，渲染结果里不能出现可执行的标签。"""
    node = shutil.which("node")
    if not node:
        import pytest

        pytest.skip("本机没有 node")

    proc = subprocess.run(
        [node, "-e", NODE_RENDER_SCRIPT, str(STATIC / "md.js")],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr

    out = json.loads(proc.stdout)

    # 段落里的原始标签被转义成文本，同时 `**` 语法照旧生效
    assert "<img" not in out["injected"]
    assert "&lt;img" in out["injected"]
    assert "<strong>加粗</strong>" in out["injected"]

    # 表格单元格同理
    assert "<script>" not in out["table"]
    assert "&lt;script&gt;" in out["table"]

