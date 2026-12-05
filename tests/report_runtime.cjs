// Runtime smoke tests for the actual report script, without a browser or dependencies.
// Simulates DOM writes only; no file actions, network, or OS integrations are called.
function runReportTests(template, execute) {
  let passed = 0;
  function assert(condition, message) {
    if (!condition) throw new Error(message);
  }
  function test(name, fn) {
    fn();
    passed++;
    if (typeof console !== 'undefined') console.log('PASS ' + name);
  }
  function render(data, config = null) {
    const blob = JSON.stringify(data).replace(/[<>&]/g, c =>
      '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
    const html = template.replace('__DELETE_CONFIG__', () => JSON.stringify(config))
                         .replace('__REPORT_DATA__', () => blob);
    const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
    assert(scripts.length === 1, 'report must have exactly one script');
    const nodes = {app: {}, meta: {}};
    const document = {
      getElementById(id) { return nodes[id]; },
      addEventListener() {}
    };
    execute(scripts[0][1], document);
    assert(typeof nodes.app.innerHTML === 'string', 'report did not render');
    return nodes.app.innerHTML;
  }
  const system = {disk_total:'100 GB',disk_used:'20 GB',disk_free:'80 GB'};
  const green = [{name:'Cache',path:'/example/cache',trash_paths:['/example/cache'],
                  risk_level:'低',size_estimate:'512 KB'}];
  const yellow = [{name:'User files',path:'/example/user',risk_level:'中'}];
  const red = [{name:'System',path:'/example/system',risk_level:'高'}];
  const unsafe = '</script><script>alert(1)</script>';
  const organization = {
    inventory: [{label:'Desktop',path:'/example/Desktop',status:'ok',
                 observed_count:1,numbered_count:1,
                 entries:[{name:unsafe,kind:'file',number_prefix:'0201'}]}],
    recommendations: [{source:'/example/Desktop/0201 report.txt',
                        target:'/example/Documents/0201/report.txt',
                        category:'0201',reason:unsafe,risk:'中',priority:'P1'}],
    desktop:{current:'1 item',target:['00 Inbox'],actions:['Keep shortcuts']},
    memory:{status:'loaded',rules:{naming_rule:'编号_名称'}},
    memory_updates:['Review first']
  };
  const report = {system,green,yellow,red,organization,
                  summary:{tier_stats:{green:'512 KB',yellow:'30 GB',red:'10 GB'}}};
  test('renders all three cleanup groups and organization in static mode', () => {
    const out = render(report);
    for (const marker of ['Cache','User files','System','文件与桌面整理',
                           '/example/Documents/0201/report.txt','00 Inbox','编号_名称']) {
      assert(out.includes(marker), 'missing ' + marker);
    }
    assert(!out.includes('data-mode='), 'static report exposed file actions');
  });
  test('escapes markup in observed names and recommendations', () => {
    const out = render(report);
    assert(!out.includes(unsafe), 'raw script in rendered HTML');
    assert(out.includes('&lt;/script&gt;&lt;script&gt;alert(1)&lt;/script&gt;'), 'missing escaped text');
  });
  test('disk bar ignores overlapping candidate estimates', () => {
    const out = render(report);
    assert(out.includes('aria-valuenow="20.00"'), 'disk bar must use observed disk totals only');
    assert(!out.includes('class="seg-green"'), 'candidate sizes must not become disk usage segments');
    assert(out.includes('512 KB'), 'candidate estimate must remain visible');
  });
  test('handles byte units', () => {
    const out = render({system:{disk_total:'1024 KB',disk_used:'512 KB',disk_free:'512 KB'}});
    assert(out.includes('aria-valuenow="50.00"'), 'KB conversion incorrect');
  });
  test('unknown and inconsistent capacity does not invent a bar', () => {
    for (const s of [{},{disk_total:'?',disk_used:'10 GB'},
                     {disk_total:'0 B',disk_used:'0 B'},
                     {disk_total:'10 GB',disk_used:'20 GB'}]) {
      const out = render({system:s});
      assert(out.includes('磁盘已用比例未知'), 'missing unknown capacity notice');
      assert(!out.includes('role="progressbar"'), 'invented capacity bar');
    }
  });
  test('older reports without organization stay usable', () => {
    const out = render({system,green});
    assert(out.includes('Cache') && out.includes('本报告没有整理数据'), 'legacy report regression');
  });
  test('interactive organization proposals expose no file-action controls', () => {
    const out = render(report,{token:'fixture',endpoint:'/action'});
    assert(out.includes('data-mode="trash"'), 'cleanup controls failed to render');
    const start = out.indexOf('<h2>文件与桌面整理</h2>');
    const end = out.indexOf('</section>',start);
    assert(start >= 0 && end > start, 'missing organization section');
    assert(!out.slice(start,end).includes('data-mode='), 'organization must not expose action controls');
  });
  return passed;
}
module.exports = {runReportTests};
if (require.main === module) {
  const fs = require('node:fs');
  const path = require('node:path');
  const vm = require('node:vm');
  const template = fs.readFileSync(path.join(__dirname,'..','assets','report_template.html'),'utf8');
  const count = runReportTests(template,(code,document) => vm.runInNewContext(code,{
    document, btoa: s => Buffer.from(s,'latin1').toString('base64')
  },{timeout:1000}));
  console.log(count + ' report runtime tests passed');
}
