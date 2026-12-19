#!/usr/bin/env python3
"""Probe public Pages from its actual origin; blocked cross-origin fetches are evidence."""
import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlparse


def redact(value):
    return re.sub(r'(https?://[^\s\"\'<>?]+)\?[^\s\"\'<>]*', r'\1?[redacted]', str(value))


def reveal_diagnostics(page):
    # The research-first UI deliberately hides this control in a details panel.
    # Open the actual summary, then use an ordinary, actionable click.
    panel = page.locator('#diagnostics')
    if panel.count() and panel.evaluate("el => el.tagName === 'DETAILS' && !el.open"):
        panel.locator(':scope > summary').click(timeout=10000)
    button = page.locator('#cors')
    button.wait_for(state='visible', timeout=10000)
    return button


def run_probe(page, url, result, expect_mirror):
    result['stage'] = 'navigate'
    response = page.goto(url, timeout=60000)
    if not response or not response.ok:
        raise RuntimeError(f'Pages navigation failed: {response.status if response else "no response"}')
    result['stage'] = 'catalogue-metadata'
    page.wait_for_function("document.querySelector('#catalogue')?.textContent.startsWith('catalogue-')", timeout=60000)
    result['stage'] = 'reveal-diagnostics'
    button = reveal_diagnostics(page)
    result['stage'] = 'run-probes'
    button.click(timeout=10000)
    # Six sequential probes may each take up to 15 seconds. Do not retry them.
    page.wait_for_function("document.querySelector('#corsResult')?.textContent.includes('results')", timeout=120000)
    result['stage'] = 'parse-probes'
    result['probes'] = json.loads(page.locator('#corsResult').text_content())
    result['labStatus'] = page.locator('#status').text_content()
    if expect_mirror:
        result['stage'] = 'verify-mirror'
        mirrors = [r for r in result['probes']['results'] if r['label'] == 'Same-origin Pages ZIP Range GET']
        if len(mirrors) != 1 or not mirrors[0].get('ok') or not mirrors[0].get('zipMagic'):
            result['status'] = 'mirror-probe-failed'
            raise RuntimeError('Expected Pages ZIP mirror did not return ZIP bytes')
    result.update(status='completed', stage='complete')


def main():
    from playwright.sync_api import sync_playwright
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', required=True)
    parser.add_argument('--expect-mirror', action='store_true')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    u = urlparse(args.url)
    if not (u.scheme == 'https' and u.netloc == 'newyear2006.github.io' and u.path.rstrip('/') == '/rac-research-toolkit' and not u.params and not u.query and not u.fragment):
        parser.error('Unexpected Pages origin or path (custom domains need explicit review)')
    args.out.mkdir(parents=True, exist_ok=True)
    result = {'origin': u.scheme + '://' + u.netloc, 'site': args.url,
              'status': 'failed', 'stage': 'launch-browser'}
    messages = []

    def record(message):
        if len(messages) < 100:
            messages.append(message)

    try:
        with sync_playwright() as pw:
            with pw.chromium.launch() as browser:
                page = browser.new_page()
                page.on('console', lambda msg: record({'kind': 'console', 'type': msg.type, 'text': redact(msg.text)[:2000]}))
                page.on('requestfailed', lambda req: record({'kind': 'requestfailed', 'url': req.url.split('?')[0], 'failure': redact(req.failure)[:2000]}))
                page.on('pageerror', lambda error: record({'kind': 'pageerror', 'text': redact(error)[:2000]}))
                run_probe(page, args.url, result, args.expect_mirror)
    except Exception as exc:
        if result['status'] != 'mirror-probe-failed':
            result['status'] = 'failed'
        result['errorType'] = type(exc).__name__
        result['error'] = redact(exc)[:4000]
        return 1
    finally:
        result['browserDiagnostics'] = messages
        text = json.dumps(result, indent=2)
        (args.out / 'pages-cors.json').write_text(text + '\n', encoding='utf-8')
        print(text)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
