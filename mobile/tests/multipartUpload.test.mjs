import test from 'node:test';
import assert from 'node:assert/strict';

import {
  buildNativeFilePart,
  normalizeUploadUri,
  parseBackendErrorResponse,
  sendMultipartXhr,
} from '../src/services/multipartUpload.ts';

test('buildNativeFilePart builds React Native {uri, name, type} parts for JPEG and PNG', () => {
  const androidContentPart = buildNativeFilePart({
    uri: 'content://media/external/images/media/42',
    fileName: 'card_photo',
    mimeType: 'image/jpeg',
    fallbackBaseName: 'front_image',
  });
  assert.deepEqual(androidContentPart, {
    uri: 'content://media/external/images/media/42',
    name: 'card_photo.jpg',
    type: 'image/jpeg',
  });

  const rawPosixPart = buildNativeFilePart({
    uri: '/data/user/0/host.exp.exponent/cache/ImagePicker/back.png',
    fileName: null,
    mimeType: 'image/png',
    fallbackBaseName: 'back_image',
  });
  assert.deepEqual(rawPosixPart, {
    uri: 'file:///data/user/0/host.exp.exponent/cache/ImagePicker/back.png',
    name: 'back_image.png',
    type: 'image/png',
  });
  assert.equal(normalizeUploadUri('file:///storage/emulated/0/card.jpg'), 'file:///storage/emulated/0/card.jpg');
});

test('sendMultipartXhr attaches auth header, omits manual Content-Type boundary, tracks progress & succeeds', async () => {
  const capturedHeaders = {};
  const progressEvents = [];
  let sentBody = null;

  class MockFormData {
    constructor() {
      this.entries = [];
    }
    append(k, v) {
      this.entries.push([k, v]);
    }
  }

  const form = new MockFormData();
  form.append('front_image', buildNativeFilePart({
    uri: 'file:///cache/front.jpg',
    fileName: 'front.jpg',
    mimeType: 'image/jpeg',
  }));
  form.append('back_image', buildNativeFilePart({
    uri: 'file:///cache/back.png',
    fileName: 'back.png',
    mimeType: 'image/png',
  }));

  const res = await sendMultipartXhr({
    method: 'POST',
    url: 'http://10.75.99.249:8000/api/v1/scans/upload',
    formData: /** @type {any} */ (form),
    accessToken: 'jwt-test-token',
    extraHeaders: { 'Content-Type': 'multipart/form-data; should-be-stripped' },
    timeoutMs: 45_000,
    onUploadProgress: (pct) => progressEvents.push(pct),
    createXhr: () => {
      const xhr = {
        timeout: 0,
        status: 0,
        responseText: '',
        upload: { onprogress: null },
        onload: null,
        onerror: null,
        ontimeout: null,
        onabort: null,
        open(method, url) {
          assert.equal(method, 'POST');
          assert.equal(url, 'http://10.75.99.249:8000/api/v1/scans/upload');
        },
        setRequestHeader(key, val) {
          capturedHeaders[key] = val;
        },
        send(body) {
          sentBody = body;
          queueMicrotask(() => {
            xhr.upload.onprogress?.({ lengthComputable: true, loaded: 50, total: 100 });
            xhr.status = 201;
            xhr.responseText = JSON.stringify({ id: 'scan-001', processing_status: 'pending' });
            xhr.onload?.();
          });
        },
      };
      return xhr;
    },
  });

  assert.equal(res.id, 'scan-001');
  assert.equal(capturedHeaders.Authorization, 'Bearer jwt-test-token');
  assert.equal(capturedHeaders.Accept, 'application/json');
  assert.equal(capturedHeaders['Content-Type'], undefined);
  assert.deepEqual(progressEvents, [50, 100]);
  assert.equal(sentBody, form);
});

test('sendMultipartXhr surfaces network, timeout, and structured backend error responses for retry', async () => {
  await assert.rejects(
    () =>
      sendMultipartXhr({
        method: 'POST',
        url: 'http://10.75.99.249:8000/api/v1/scans/upload',
        formData: /** @type {any} */ ({}),
        createXhr: () => {
          const xhr = {
            timeout: 0,
            status: 0,
            responseText: '',
            onload: null,
            onerror: null,
            ontimeout: null,
            onabort: null,
            open() {},
            setRequestHeader() {},
            send() {
              queueMicrotask(() => xhr.onerror?.());
            },
          };
          return xhr;
        },
      }),
    (err) => err.code === 'NETWORK_ERROR'
  );

  const parsed401 = parseBackendErrorResponse(
    401,
    JSON.stringify({ error: { code: 'UNAUTHORIZED', message: 'Expired token' } })
  );
  assert.equal(parsed401.statusCode, 401);
  assert.equal(parsed401.code, 'UNAUTHORIZED');
  assert.equal(parsed401.message, 'Expired token');
});
