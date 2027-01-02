import { defineConfig, devices } from '@playwright/test';
// LIVE=https://… runs the few tests in live.spec.js against a published copy instead of the files here
const live = process.env.LIVE, port = +(process.env.PORT || 4173), soft = !!(process.env.CI || process.env.SOFT);
// GitHub's machines have no graphics card: the 3D is drawn by the processor there, so in a smaller window and without the animations
const desktop = {viewport:soft ? {width:1100, height:640} : {width:1440, height:900}}, calm = soft ? {contextOptions:{reducedMotion:'reduce'}} : {};
const gl = {launchOptions:{args:soft ? ['--enable-unsafe-swiftshader', '--use-angle=swiftshader'] : ['--enable-gpu', '--ignore-gpu-blocklist']}};
export default defineConfig({
  testDir: '.', timeout: soft ? 180_000 : 90_000, // some of GitHub's machines take half as long again as others
  expect: {timeout:20_000}, fullyParallel: true, forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0, workers: soft ? 2 : 4,
  reporter: process.env.CI ? [['github'], ['list'], ['html', {open:'never'}]] : 'list',
  use: {baseURL:live || `http://127.0.0.1:${port}`, trace:'retain-on-failure', screenshot:'only-on-failure', ...calm},
  testMatch: live ? 'live.spec.js' : '*.spec.js',
  webServer: live ? undefined : {command:`node serve.mjs ${port}`, port, reuseExistingServer:false},
  projects: [
    {name:'chromium', use:{browserName:'chromium', ...desktop, ...gl}},
    {name:'phone', use:{...devices['Pixel 7'], ...gl}, testMatch:live ? 'live.spec.js' : ['flows.spec.js', 'flows-touch.spec.js', 'live.spec.js', 'offline.spec.js']},
    ...(live ? [] : [
      {name:'firefox', use:{browserName:'firefox', ...desktop}, testMatch:['flows.spec.js', 'live.spec.js', 'offline.spec.js']},
      {name:'webkit', use:{browserName:'webkit', ...desktop}, testMatch:['flows.spec.js', 'live.spec.js', 'offline.spec.js']},
      {name:'iphone', use:{...devices['iPhone 15']}, testMatch:['flows.spec.js', 'live.spec.js', 'offline.spec.js']},
    ]),
  ],
});
