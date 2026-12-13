import test from 'node:test';
import assert from 'node:assert/strict';

import {
  buildNativeContactRecord,
  classifyNativePermissionResponse,
  runNativePhonebookSave,
} from '../src/services/nativeContactMapper.ts';

test('permission classifier distinguishes granted, denied, and permanently_denied', () => {
  assert.equal(classifyNativePermissionResponse({ granted: true, canAskAgain: true }), 'granted');
  assert.equal(classifyNativePermissionResponse({ granted: false, canAskAgain: true }), 'denied');
  assert.equal(
    classifyNativePermissionResponse({ granted: false, canAskAgain: false }),
    'permanently_denied'
  );
  assert.equal(classifyNativePermissionResponse(null), 'unavailable');
});

test('buildNativeContactRecord maps multiple phones, emails, company, title, URLs & address', () => {
  const rec = buildNativeContactRecord({
    fullName: 'Aarav Sharma',
    companyName: 'SmartConnect Labs',
    jobTitle: 'Principal AI Architect',
    phones: ['+1 415-555-0192', '+91 98765 43210'],
    emails: ['aarav@smartconnect.ai', 'personal@example.com'],
    websites: ['https://smartconnect.ai'],
    linkedinUrl: 'https://linkedin.com/in/aarav',
    address: '100 Market St, San Francisco',
    notes: 'VIP Contact',
  });

  assert.equal(rec.givenName, 'Aarav');
  assert.equal(rec.familyName, 'Sharma');
  assert.equal(rec.company, 'SmartConnect Labs');
  assert.equal(rec.jobTitle, 'Principal AI Architect');
  assert.equal(rec.phones?.length, 2);
  assert.equal(rec.emails?.length, 2);
  assert.equal(rec.urlAddresses?.length, 2);
  assert.equal(rec.addresses?.[0]?.street, '100 Market St, San Francisco');
  assert.equal(rec.note, 'VIP Contact');
});

test('runNativePhonebookSave handles web unavailable, denied, permanently_denied, and Android/iOS create', async () => {
  const sample = {
    fullName: 'Priya Nair',
    phones: ['+1 415 555 0199'],
    emails: ['priya@velocecloud.io'],
    websites: [],
  };

  const webRes = await runNativePhonebookSave(sample, { platformOS: 'web' });
  assert.equal(webRes.saved, false);
  assert.equal(webRes.permissionState, 'unavailable');

  const deniedRes = await runNativePhonebookSave(sample, {
    platformOS: 'android',
    requestPermissionsAsync: async () => ({ granted: false, canAskAgain: true }),
    createContact: async () => ({ id: 'never' }),
  });
  assert.equal(deniedRes.saved, false);
  assert.equal(deniedRes.permissionState, 'denied');

  const blockedRes = await runNativePhonebookSave(sample, {
    platformOS: 'android',
    requestPermissionsAsync: async () => ({ granted: false, canAskAgain: false }),
    createContact: async () => ({ id: 'never' }),
  });
  assert.equal(blockedRes.saved, false);
  assert.equal(blockedRes.permissionState, 'permanently_denied');

  let capturedRecord = null;
  const androidRes = await runNativePhonebookSave(sample, {
    platformOS: 'android',
    requestPermissionsAsync: async () => ({ granted: true, canAskAgain: true }),
    createContact: async (rec) => {
      capturedRecord = rec;
      return { id: 'native-42' };
    },
  });
  assert.equal(androidRes.saved, true);
  assert.equal(androidRes.nativeContactId, 'native-42');
  assert.ok(capturedRecord);
});
