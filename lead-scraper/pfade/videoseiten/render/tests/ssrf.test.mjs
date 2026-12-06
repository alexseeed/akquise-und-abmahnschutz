import test from 'node:test';
import assert from 'node:assert/strict';
import { anfrageErlaubt, privateAdresse } from '../render.mjs';

// AC-Abweichung: SSRF-Schutz des Renderers (Review-Auflage PR #14).

test('privateAdresse kennt jede Bereichsgrenze', () => {
  const faelle = [
    // [adresse, privat]
    ['0.0.0.1', true], ['1.2.3.4', false],
    ['10.0.0.1', true], ['9.255.255.255', false], ['11.0.0.1', false],
    ['100.63.255.255', false], ['100.64.0.1', true], ['100.127.255.255', true], ['100.128.0.1', false],
    ['127.0.0.1', true], ['128.0.0.1', false],
    ['169.254.1.1', true], ['169.253.1.1', false],
    ['172.15.255.255', false], ['172.16.0.1', true], ['172.31.255.255', true], ['172.32.0.1', false],
    ['192.168.0.1', true], ['192.167.1.1', false],
    ['198.17.255.255', false], ['198.18.0.1', true], ['198.19.0.1', true], ['198.20.0.1', false],
    ['8.8.8.8', false],
    ['::', true], ['::1', true], ['::2', false],
    ['fc00::1', true], ['fd00::1', true], ['fbff::1', false], ['fe00::1', false],
    ['fe80::1', true], ['febf:ffff::1', true], ['fec0::1', false],
    ['::ffff:10.0.0.1', true], ['::ffff:7f00:1', true], ['::ffff:8.8.8.8', false],
    ['2a02:4780::1', false], ['2001:db8::1', false],
    ['keine-ip', false], ['', false],
  ];
  for (const [ip, erwartet] of faelle) assert.equal(privateAdresse(ip), erwartet, ip);
});

test('anfrageErlaubt mit gefaelschtem lookup', async () => {
  const nurOeffentlich = async () => [{ address: '93.184.216.34', family: 4 }];
  const einePrivat = async () => [{ address: '93.184.216.34', family: 4 }, { address: '10.0.0.5', family: 4 }];
  const fehler = async () => { throw new Error('EAI_AGAIN'); };
  const darfNichtAufgerufenWerden = async () => { throw new Error('lookup wurde aufgerufen'); };
  const leer = async () => [];

  assert.equal(await anfrageErlaubt('https://firma.example/', nurOeffentlich), true);
  assert.equal(await anfrageErlaubt('https://firma.example/', einePrivat), false);
  assert.equal(await anfrageErlaubt('https://firma.example/', fehler), false);
  assert.equal(await anfrageErlaubt('https://firma.example/', leer), false);
  assert.equal(await anfrageErlaubt('data:image/png;base64,iVBORw0KGgo=', darfNichtAufgerufenWerden), true);
  assert.equal(await anfrageErlaubt('blob:https://firma.example/uuid', darfNichtAufgerufenWerden), true);
  assert.equal(await anfrageErlaubt('file:///etc/passwd', darfNichtAufgerufenWerden), false);
  assert.equal(await anfrageErlaubt('ftp://firma.example/x', darfNichtAufgerufenWerden), false);
  assert.equal(await anfrageErlaubt('https://8.8.8.8/', darfNichtAufgerufenWerden), true);
  assert.equal(await anfrageErlaubt('https://10.0.0.5/', darfNichtAufgerufenWerden), false);
  assert.equal(await anfrageErlaubt('https://[fd00::1]/', darfNichtAufgerufenWerden), false);
  assert.equal(await anfrageErlaubt('https://nutzer:geheim@firma.example/', darfNichtAufgerufenWerden), false);
  assert.equal(await anfrageErlaubt('keine-url', darfNichtAufgerufenWerden), false);
  assert.equal(await anfrageErlaubt('http://localhost/', darfNichtAufgerufenWerden), false);
});

test('anfrageErlaubt: ALLOW_PRIVATE_WEBSITES hebt alles aus (nur Tests)', async () => {
  const fehler = async () => { throw new Error('EAI_AGAIN'); };
  process.env.ALLOW_PRIVATE_WEBSITES = '1';
  try {
    assert.equal(await anfrageErlaubt('https://10.0.0.5/', fehler), true);
  } finally {
    delete process.env.ALLOW_PRIVATE_WEBSITES;
  }
});
