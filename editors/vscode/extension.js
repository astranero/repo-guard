"use strict";

const vscode = require("vscode");
const { LanguageClient, TransportKind } = require("vscode-languageclient/node");

let client = null;

/**
 * Activate the thin repo-guard LSP 3.17 client over stdio.
 * @param {vscode.ExtensionContext} context
 */
function activate(context) {
  const cfg = vscode.workspace.getConfiguration("repoGuard");
  const command = cfg.get("executablePath") || "repo-guard";
  const serverOptions = {
    command,
    args: ["lsp"],
    transport: TransportKind.stdio,
  };
  const clientOptions = {
    documentSelector: [
      { scheme: "file", language: "python" },
      { scheme: "file", language: "typescript" },
      { scheme: "file", language: "typescriptreact" },
      { scheme: "file", language: "javascript" },
      { scheme: "file", language: "go" },
      { scheme: "file", language: "rust" },
    ],
  };
  client = new LanguageClient("repoGuardLsp", "repo-guard LSP", serverOptions, clientOptions);
  void client.start();
  context.subscriptions.push({
    dispose: () => (client ? client.stop() : undefined),
  });
}

function deactivate() {
  return client ? client.stop() : undefined;
}

module.exports = { activate, deactivate };
