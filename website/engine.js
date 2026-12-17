// Runs review_roast inside the browser, off the page's thread. The review never leaves this tab.
import {loadPyodide} from "./pyodide/pyodide.mjs";

async function start() {
  const python = await loadPyodide();
  const response = await fetch("review_roast.zip");
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  python.unpackArchive(await response.arrayBuffer(), "zip");
  return python.pyimport("review_roast.page_api").answer_json;
}

const ready = start();
ready.then(() => postMessage({ready: true}), () => postMessage({failed: true}));

onmessage = async ({data: {id, path, body}}) => {
  const answer = await ready.catch(() => null);
  if (answer) postMessage({id, ...JSON.parse(answer(path, body))});
};
