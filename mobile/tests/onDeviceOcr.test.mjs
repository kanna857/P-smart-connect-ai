import test from 'node:test';
import assert from 'node:assert/strict';

import {
  resolveOptionalTextExtractor,
  runOnDeviceOcrWithFallback,
} from '../src/services/onDeviceOcrMapper.ts';

test('returns null cleanly in Expo Go when ExpoTextExtractor native module is absent', async () => {
  const unavailable = resolveOptionalTextExtractor(() => null);
  assert.equal(unavailable, null);

  const ocrResult = await runOnDeviceOcrWithFallback(
    'file:///data/user/0/host.exp.exponent/cache/front.jpg',
    'android',
    () => null
  );
  assert.equal(ocrResult, null);
});

test('returns null safely when module throws or isSupported is false', async () => {
  const throwingResult = await runOnDeviceOcrWithFallback(
    'file:///cache/front.jpg',
    'android',
    () => {
      throw new Error("Cannot find native module 'ExpoTextExtractor'");
    }
  );
  assert.equal(throwingResult, null);

  const unsupportedResult = await runOnDeviceOcrWithFallback(
    'file:///cache/front.jpg',
    'android',
    () => ({
      isSupported: false,
      extractTextFromImage: async () => ['ignored'],
    })
  );
  assert.equal(unsupportedResult, null);
});

test('uses on-device ExpoTextExtractor in custom dev build and falls back safely if native call fails', async () => {
  let receivedUri = '';
  const success = await runOnDeviceOcrWithFallback(
    'file:///storage/emulated/0/front.jpg',
    'android',
    () => ({
      isSupported: true,
      extractTextFromImage: async (uri) => {
        receivedUri = uri;
        return ['Elena Vance\nSystems Architect', '  elena@orbitalcloud.io  '];
      },
    })
  );
  assert.equal(receivedUri, '/storage/emulated/0/front.jpg');
  assert.deepEqual(success, {
    provider: 'on-device-mlkit',
    lines: ['Elena Vance', 'Systems Architect', 'elena@orbitalcloud.io'],
  });

  const failedCall = await runOnDeviceOcrWithFallback(
    'file:///storage/emulated/0/front.jpg',
    'android',
    () => ({
      isSupported: true,
      extractTextFromImage: async () => {
        throw new Error('ML Kit analyzer error');
      },
    })
  );
  assert.equal(failedCall, null);
});
