'use strict';
const Module = require('node:module');
const originalLoad = Module._load;
Module._load = function (request, parent, isMain) {
  const original = originalLoad.call(this, request, parent, isMain);
  if (request !== './grid_trial_test.js' || !parent?.filename.endsWith('/geometry-web/grid_system_test.js')) return original;
  return async function (harness) {
    const condition = "!!document.querySelector('.reference-impact[open]')";
    async function observe(outcome) {
      const state = await harness.eval_(`(() => ({
        status: document.querySelector('#igDraftNote')?.textContent || document.querySelector('#igStatus')?.textContent,
        error: document.querySelector('#igStatus')?.classList.contains('ig-error'),
        name: document.querySelector('#igName')?.value,
        drafts: ReferenceWorkspace.readGridDrafts().drafts.length,
        visiblePreview: !!document.querySelector('.reference-impact[open]'),
        workspace: document.querySelector('#infiniteGridWorkspace')?.open
      }))()`);
      console.log('P78_OBSERVED_STATE', JSON.stringify({outcome, ...state}));
    }
    return original({...harness, waitForUI: async (...args) => {
      if (args[0] !== condition) return harness.waitForUI(...args);
      let result;
      try { result = await harness.waitForUI(...args); }
      catch (error) { await observe('timeout'); throw error; }
      await observe('preview');
      return result;
    }});
  };
};
