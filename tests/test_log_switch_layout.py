"""UI regression: the log switch is a stateful choice, never a navigation action."""
from pathlib import Path
HTML = (Path(__file__).resolve().parent.parent / 'index.html').read_text(encoding='utf-8')

def test_log_switch_before_continue():
    assert HTML.index('id="continueLogSetup"') < HTML.index('id="continueSetup"')
    assert 'role="switch" aria-checked="false"' in HTML
    assert 'id="logSwitchStatus">OFF</strong>' in HTML

def test_switch_is_option_not_navigation():
    assert 'let logSheetEnabled=false;' in HTML
    assert 'logSheetEnabled=!logSheetEnabled;' in HTML
    assert 'logSetupRequested=logSheetEnabled;' in HTML
    handler = HTML.split('$("continueLogSetup").addEventListener("click",()=>{', 1)[1].split('});', 1)[0]
    assert 'chooseDevices(' not in handler
    assert 'window.location' not in handler
    assert 'logSheetEnabled=!logSheetEnabled;' in handler

def test_switch_restricted_to_supported_export():
    assert 'const logAvailable=Boolean(selectedExportsSupported() && ["minimed600","minimed700"].includes(selectedPump));' in HTML
    assert 'logButton.disabled=!logAvailable;' in HTML
    assert 'if(!logAvailable)logSheetEnabled=false;' in HTML
    assert 'logButton.setAttribute("aria-checked",String(logSheetEnabled));' in HTML

def test_continue_label_reflects_toggle():
    assert 'Continue to glucose, basal review & log sheet  →' in HTML
    assert 'Continue to glucose & basal review  →' in HTML

def test_feedback_full_width_outside_title_column():
    first_div_end = HTML.index('</div><div class="results-tools">', HTML.index('id="analysisGreeting"'))
    feedback_location = HTML.index('id="glucoseFeedback"')
    assert feedback_location > first_div_end
    assert '.result-title>#glucoseFeedback{grid-column:1/-1;' in HTML
