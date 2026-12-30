import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';
const source = readFileSync(new URL('../web/emoji_palette.js', import.meta.url), 'utf8');
const reorder = new Function('paletteWidget', 'textWidget', source.slice(source.indexOf('            paletteWidget.serialize = false;'), source.indexOf('            toggle.addEventListener')));
const names = ['mode','text','seed','control_after_generate','steps','cfg_text','cfg_reference','cfg_caption','seconds','duration_scale','device','precision','codec_device','allow_download','caption','unload_after_generate','model_name','dynamic_vram','speaker_embedding','speaker_uncond_mode','lora_adapter','lora_strength','split_rare_tokens','attention_backend','length_check','long_generation','chunk_max_chars','pause_ms','style_caption','cfg_style','cfg_tag','original_text','codec_model','predict_only','cuda_graph'];
function node() {
    const values = ['text','',0,'fixed',40,3,5,3,0,1,'auto','fp32','cpu',true,'',false,'Irodori-TTS-v4.1-Small',true,'none','mask','none',1,true,'auto',false,false,80,250,'',5,5,'','standard',false];
    const n = {
        widgets: names.map((name,i)=>({name,value:values[i]})),
        configure(info) { this.widgets.filter(w=>w.serialize!==false).forEach((w,i)=>{w.value=info.widgets_values[i]}); },
        serializeFromStoreState() { return { widgets_values:this.widgets.filter(w=>w.serialize!==false).map(w=>w.value) }; },
    };
    const palette = {name:'irodori_emoji_palette'};
    n.widgets.push(palette);
    reorder.call(n,palette,n.widgets[1]);
    return n;
}
test('all legacy samples restore and serialize in canonical order',()=>{
    for(const file of readdirSync(new URL('../examples/',import.meta.url)).filter(f=>f.endsWith('.json'))) {
        const data=JSON.parse(readFileSync(new URL(`../examples/${file}`,import.meta.url),'utf8'));
        const info=data.nodes.find(n=>n.type==='IrodoriTTSGenerate');
        if (!info) continue; // Other generators have their own widget schemas.
        const n=node(); n.configure(info);
        assert.deepEqual(n.serializeFromStoreState().widgets_values.slice(0,info.widgets_values.length),info.widgets_values,file);
        assert.deepEqual(n.widgets.slice(0,5).map(w=>w.name),['mode','text','irodori_emoji_palette','model_name','seed']);
        assert.equal(n.widgets.find(w=>w.name==='dynamic_vram').value,true);
    }
});
test('edited model and seed survive save/reload without changing input data',()=>{
    const n=node(); n.widgets.find(w=>w.name==='model_name').value='Irodori-TTS-v4-Large';
    n.widgets.find(w=>w.name==='seed').value=9988;
    const saved=n.serializeFromStoreState(), before=structuredClone(saved), restored=node(); restored.configure(saved);
    assert.deepEqual(saved,before);
    assert.deepEqual(restored.serializeFromStoreState(),saved);
    assert.equal(saved.widgets_values[16],'Irodori-TTS-v4-Large');
    assert.equal(saved.widgets_values[2],9988);
});
test('named workflow values restore independently of visual order',()=>{
    const n=node(); n.configure({widgets_values:[],widgets_values_named:{model_name:'Irodori-TTS-v4-Large',seed:42}});
    assert.equal(n.serializeFromStoreState().widgets_values[16],'Irodori-TTS-v4-Large');
    assert.equal(n.serializeFromStoreState().widgets_values[2],42);
});

test('rare-token split setting survives visual reorder and save/reload',()=>{
    const n=node(); n.widgets.find(w=>w.name==='split_rare_tokens').value=false;
    const saved=n.serializeFromStoreState(), restored=node(); restored.configure(saved);
    assert.equal(saved.widgets_values[22],false);
    assert.equal(restored.widgets.find(w=>w.name==='split_rare_tokens').value,false);
});

test('attention backend and length check are appended after existing workflow values', () => {
    const n = node();
    n.widgets.find(w => w.name === 'attention_backend').value = 'comfy_kitchen';
    n.widgets.find(w => w.name === 'length_check').value = true;
    const saved = n.serializeFromStoreState();
    const restored = node();
    restored.configure(saved);
    assert.equal(saved.widgets_values[23], 'comfy_kitchen');
    assert.equal(saved.widgets_values[24], true);
    assert.equal(restored.widgets.find(w => w.name === 'length_check').value, true);
    assert.equal(restored.widgets.find(w => w.name === 'attention_backend').value, 'comfy_kitchen');
});

test('long generation controls round-trip after older workflow values', () => {
    const n = node();
    for (const [name, value] of Object.entries({ long_generation: true, chunk_max_chars: 60, pause_ms: 0 })) {
        n.widgets.find(w => w.name === name).value = value;
    }
    const saved = n.serializeFromStoreState();
    assert.deepEqual(saved.widgets_values.slice(25,28), [true, 60, 0]);
    const restored = node();
    restored.configure(saved);
    assert.deepEqual(restored.serializeFromStoreState().widgets_values, saved.widgets_values);
});

test('decoder and prediction settings follow the v5 fields and survive reload', () => {
    const n = node();
    n.widgets.find(w => w.name === 'codec_model').value = 'fast';
    n.widgets.find(w => w.name === 'predict_only').value = true;
    n.widgets.find(w => w.name === 'cuda_graph').value = true;
    const saved = n.serializeFromStoreState();
    assert.deepEqual(saved.widgets_values.slice(32), ['fast', true, true]);
    const restored = node();
    restored.configure(saved);
    assert.deepEqual(restored.serializeFromStoreState().widgets_values, saved.widgets_values);
});
