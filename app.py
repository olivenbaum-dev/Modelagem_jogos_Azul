#!/usr/bin/env python
"""Web server runner.

Classes neste módulo:
    - :py:class:`MyServer` gerencia todas as rotas HTTP da aplicação web.

.. codeauthor:: Carlo Oliveira <carlo@nce.ufrj.br>

Changelog
---------
.. versionadded::    26.11
   |br| Initial server implementation (04).
   |br| Working version with Bottle, Bulma & Brython (11).

.. versionadded::    26.12
   |br| Limpeza de folha de estilo duplicada e suporte à rota de favicon.

|   **Open Source Notification:** This file is part of open source program **Azul**
|   **Copyright © 2026  Carlo Oliveira** <carlo@nce.ufrj.br>,
|   **SPDX-License-Identifier:** `GNU General Public License v3.0 or later <https://is.gd/3Udt>`_.
|   `Labase <https://labase.github.io/>`_ - `NCE <https://portal.nce.ufrj.br>`_ - `UFRJ <https://ufrj.br/>`_.
"""
from bottle import Bottle, run, static_file

#: Template HTML principal com Bulma CSS e inicialização do Brython.
BODY = '''
<!DOCTYPE html>
<html lang="pt-br">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Azul</title>
  <link rel="icon" type="image/x-icon" href="/favicon.ico">
  <link rel="apple-touch-icon" sizes="192x192" href="/brasao-azul-192.png">
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bulma@1.0.4/css/bulma.min.css">
  <script src="https://cdnjs.cloudflare.com/ajax/libs/brython/3.15.0/brython.min.js" integrity="sha512-G0CChqkpHKCjVgLM0se6TLfQ0fqmoFqvr5XCONxzF2GoiQmStnd76lKmMLGo/g32mzP3qmIPalp4z+qICfAPYw==" crossorigin="anonymous" referrerpolicy="no-referrer"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/brython/3.15.0/brython_stdlib.min.js" integrity="sha512-vUqnWPo3+2xMHld57vH6JZjWcUEAofzKGs4egBxZdPMC+IPyRrwe3usgCdmV3jP1xaEENJnou/M0EnP5npDuig==" crossorigin="anonymous" referrerpolicy="no-referrer"></script>
  <script src="https://unpkg.com/peerjs@1.5.4/dist/peerjs.min.js"></script>
  <script>
    (function () {
      var peer = null;
      var guestConn = null;
      var hostConn = null;
      var connectTimer = null;
      var destroyTimer = null;

      function clearTimer() {
        if (connectTimer !== null) {
          clearTimeout(connectTimer);
          connectTimer = null;
        }
      }

      function clearDestroyTimer() {
        if (destroyTimer !== null) {
          clearTimeout(destroyTimer);
          destroyTimer = null;
        }
      }

      function safeDestroy() {
        clearTimer();
        clearDestroyTimer();
        try { if (guestConn) guestConn.close(); } catch (e) {}
        try { if (hostConn) hostConn.close(); } catch (e) {}
        try { if (peer) peer.destroy(); } catch (e) {}
        guestConn = null;
        hostConn = null;
        peer = null;
      }

      function isValidMsg(msg) {
        return msg && typeof msg === "object" && typeof msg.tipo === "string";
      }

      window.AzulP2P = {
        disponivel: function () {
          return typeof window.Peer === "function";
        },
        encerrar: function (atrasoMs) {
          if (typeof atrasoMs === "number" && atrasoMs > 0) {
            clearTimer();
            clearDestroyTimer();
            destroyTimer = setTimeout(function () {
              destroyTimer = null;
              safeDestroy();
            }, atrasoMs);
            return;
          }
          safeDestroy();
        },
        criarSala: function (codigo, peerId, callbacks) {
          safeDestroy();
          if (typeof window.Peer !== "function") {
            callbacks.onErro("sinalizacao", "Biblioteca PeerJS indisponível. Verifique sua conexão com a internet.");
            return;
          }
          try {
            peer = new window.Peer(peerId);
          } catch (e) {
            callbacks.onErro("sinalizacao", "Não foi possível iniciar a conexão P2P.");
            return;
          }

          var finalizado = false;
          connectTimer = setTimeout(function () {
            if (!finalizado) {
              finalizado = true;
              safeDestroy();
              callbacks.onErro(
                "sinalizacao",
                "Tempo esgotado ao criar a sala (15s). Verifique sua conexão e tente novamente."
              );
            }
          }, 15000);

          peer.on("open", function () {
            if (finalizado) return;
            finalizado = true;
            clearTimer();
            callbacks.onSalaCriada(codigo);
          });

          peer.on("connection", function (conn) {
            if (guestConn) {
              conn.on("open", function () {
                try {
                  conn.send({
                    tipo: "erro",
                    codigo: "sala_cheia",
                    mensagem: "Esta sala já está cheia (máximo de 2 jogadores)."
                  });
                } catch (e) {}
                setTimeout(function () {
                  try { conn.close(); } catch (e) {}
                }, 200);
              });
              return;
            }

            guestConn = conn;
            conn.on("open", function () {
              callbacks.onConvidadoConectado();
            });
            conn.on("data", function (data) {
              if (!isValidMsg(data)) return;
              callbacks.onMensagem(JSON.stringify(data));
            });
            conn.on("close", function () {
              if (guestConn === conn) {
                guestConn = null;
                callbacks.onConvidadoDesconectado();
              }
            });
            conn.on("error", function () {
              if (guestConn === conn) {
                guestConn = null;
                callbacks.onConvidadoDesconectado();
              }
            });
          });

          peer.on("error", function (err) {
            var tipo = err && err.type ? err.type : "erro";
            if (tipo === "unavailable-id") {
              finalizado = true;
              safeDestroy();
              callbacks.onIdIndisponivel();
              return;
            }
            if (!finalizado) {
              finalizado = true;
              safeDestroy();
            }
            if (tipo === "network" || tipo === "server-error" || tipo === "socket-error" || tipo === "socket-closed") {
              callbacks.onErro("sinalizacao", "Serviço de sinalização indisponível no momento. Tente novamente.");
              return;
            }
            callbacks.onErro("conexao", "Erro na conexão P2P (" + tipo + ").");
          });
        },
        entrarSala: function (peerId, callbacks) {
          safeDestroy();
          if (typeof window.Peer !== "function") {
            callbacks.onErro("sinalizacao", "Biblioteca PeerJS indisponível. Verifique sua conexão com a internet.");
            return;
          }
          try {
            peer = new window.Peer();
          } catch (e) {
            callbacks.onErro("sinalizacao", "Não foi possível iniciar a conexão P2P.");
            return;
          }

          var finalizado = false;
          connectTimer = setTimeout(function () {
            if (!finalizado) {
              finalizado = true;
              safeDestroy();
              callbacks.onErro(
                "timeout",
                "Tempo esgotado ao conectar à sala (15s). Possível bloqueio de rede, firewall ou NAT."
              );
            }
          }, 15000);

          peer.on("open", function () {
            if (finalizado) return;
            var conn = peer.connect(peerId, { reliable: true });
            hostConn = conn;

            conn.on("open", function () {
              if (finalizado) return;
              finalizado = true;
              clearTimer();
              callbacks.onConectado();
            });

            conn.on("data", function (data) {
              if (!isValidMsg(data)) return;
              callbacks.onMensagem(JSON.stringify(data));
            });

            conn.on("close", function () {
              clearTimer();
              if (!finalizado) {
                finalizado = true;
                callbacks.onErro("inexistente", "Não foi possível completar a conexão com a sala.");
              } else {
                callbacks.onDesconectado();
              }
            });

            conn.on("error", function () {
              clearTimer();
              if (!finalizado) {
                finalizado = true;
                callbacks.onErro("conexao", "Falha na conexão direta com o anfitrião (rede/NAT).");
              } else {
                callbacks.onDesconectado();
              }
            });
          });

          peer.on("error", function (err) {
            clearTimer();
            var tipo = err && err.type ? err.type : "erro";
            if (!finalizado) {
              finalizado = true;
              safeDestroy();
              if (tipo === "peer-unavailable") {
                callbacks.onErro("inexistente", "Sala não encontrada ou já encerrada pelo anfitrião.");
                return;
              }
              if (tipo === "network" || tipo === "server-error" || tipo === "socket-error") {
                callbacks.onErro("sinalizacao", "Sinalização indisponível. Verifique sua conexão e tente de novo.");
                return;
              }
              callbacks.onErro("conexao", "Não foi possível conectar à sala (" + tipo + ").");
            }
          });
        },
        enviar: function (jsonStr) {
          var payload;
          try {
            payload = JSON.parse(jsonStr);
          } catch (e) {
            return false;
          }
          var conn = hostConn || guestConn;
          if (conn && conn.open) {
            try {
              conn.send(payload);
              return true;
            } catch (e) {
              return false;
            }
          }
          return false;
        },
        copiarTexto: function (texto) {
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(texto).catch(function () {});
            return true;
          }
          var ta = document.createElement("textarea");
          ta.value = texto;
          ta.style.position = "fixed";
          ta.style.opacity = "0";
          document.body.appendChild(ta);
          ta.select();
          var ok = false;
          try { ok = document.execCommand("copy"); } catch (e) {}
          document.body.removeChild(ta);
          return ok;
        }
      };
    })();
  </script>
  <style>
    :root {
      --bg-mesa: #060913;
      --bg-mesa-deep: #04060d;
      --bg-papel: #0e1422;
      --bg-papel-2: #121a2b;
      --bg-slot: #151c2d;
      --bg-elevated: #1c253a;
      --ink: #f3ead8;
      --ink-muted: #b8ab93;
      --ouro: #dfc07a;
      --ouro-brilho: #edd59a;
      --borda-madeira: #a88342;
      --borda-suave: rgba(168, 131, 66, 0.36);
      --cor-humano: #1565c0;
      --cor-pc: #15803d;
      --focus-ring: #eab308;
      --font-display: "Palatino Linotype", "Book Antiqua", Palatino, Georgia, "Times New Roman", serif;
      --font-ui: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      --azulejo-pattern: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='72' height='72' viewBox='0 0 72 72'%3E%3Cg fill='none' stroke='%23dfc07a' stroke-opacity='0.045' stroke-width='0.9'%3E%3Cpath d='M36 0L72 36L36 72L0 36Z'/%3E%3Ccircle cx='36' cy='36' r='14'/%3E%3Cpath d='M36 10V62M10 36H62' stroke-opacity='0.03'/%3E%3C/g%3E%3Cg fill='none' stroke='%233b82f6' stroke-opacity='0.045' stroke-width='0.8'%3E%3Crect x='14' y='14' width='44' height='44' rx='2'/%3E%3C/g%3E%3C/svg%3E");
    }

    *, *::before, *::after {
      box-sizing: border-box;
    }

    html {
      color-scheme: dark;
      background-color: var(--bg-mesa);
      scrollbar-color: rgba(168, 131, 66, 0.45) var(--bg-mesa-deep);
      scrollbar-width: thin;
    }

    body {
      margin: 0;
      padding: 0.75rem 1rem 1rem;
      min-height: 100vh;
      font-family: var(--font-ui);
      color: var(--ink);
      background-color: var(--bg-mesa);
      background-image:
        radial-gradient(ellipse 90% 55% at 50% 0%, rgba(21, 90, 170, 0.16) 0%, transparent 72%),
        var(--azulejo-pattern);
      overflow-x: hidden;
      overflow-x: clip;
    }

    ::selection {
      background-color: rgba(21, 101, 192, 0.55);
      color: var(--ink);
    }

    /* Tela de carregamento inicial antes do Brython montar */
    #loading-screen {
      display: flex;
      align-items: center;
      justify-content: center;
      min-height: calc(100vh - 2rem);
    }

    .loading-card {
      background: linear-gradient(175deg, rgba(18, 26, 43, 0.96) 0%, rgba(10, 14, 24, 0.98) 100%);
      border: 1.5px solid var(--borda-madeira);
      border-radius: 14px;
      padding: 2rem 2.5rem;
      text-align: center;
      box-shadow:
        0 18px 44px rgba(0, 0, 0, 0.65),
        inset 0 1px 0 rgba(237, 213, 154, 0.16);
    }

    .azul-spinner {
      width: 40px;
      height: 40px;
      margin: 0 auto 1rem;
      border-radius: 50%;
      border: 3.5px solid rgba(223, 192, 122, 0.16);
      border-top-color: #3b82f6;
      border-right-color: var(--ouro);
      animation: azul-spin 0.85s linear infinite;
    }

    @keyframes azul-spin {
      to { transform: rotate(360deg); }
    }

    /* Azulejos cerâmicos com esmalte, relevo e motivo geométrico discreto por cor */
    .cor-0, .cor-1, .cor-2, .cor-3, .cor-4 {
      position: relative;
      background-origin: border-box;
    }

    .cor-0 {
      background-color: #1565c0 !important;
      background-image:
        linear-gradient(145deg, rgba(255, 255, 255, 0.28) 0%, rgba(255, 255, 255, 0.04) 42%, rgba(6, 24, 58, 0.42) 100%),
        radial-gradient(circle at 50% 50%, transparent 26%, rgba(191, 219, 254, 0.2) 28% 34%, transparent 36%),
        linear-gradient(45deg, transparent 47%, rgba(191, 219, 254, 0.14) 49% 51%, transparent 53%),
        linear-gradient(-45deg, transparent 47%, rgba(191, 219, 254, 0.14) 49% 51%, transparent 53%);
    }

    .cor-1 {
      background-color: #dfa310 !important;
      background-image:
        linear-gradient(145deg, rgba(255, 251, 224, 0.42) 0%, rgba(255, 255, 255, 0.06) 44%, rgba(113, 63, 18, 0.42) 100%),
        radial-gradient(circle at 50% 50%, rgba(255, 250, 214, 0.34) 0 22%, transparent 24%),
        radial-gradient(circle at 50% 50%, transparent 46%, rgba(120, 53, 15, 0.18) 48% 54%, transparent 56%);
    }

    .cor-2 {
      background-color: #c62828 !important;
      background-image:
        linear-gradient(145deg, rgba(255, 220, 220, 0.28) 0%, rgba(255, 255, 255, 0.03) 44%, rgba(69, 10, 10, 0.48) 100%),
        linear-gradient(90deg, transparent 46%, rgba(254, 202, 202, 0.18) 49% 51%, transparent 54%),
        linear-gradient(0deg, transparent 46%, rgba(254, 202, 202, 0.18) 49% 51%, transparent 54%);
    }

    .cor-3 {
      background-color: #1c222b !important;
      background-image:
        linear-gradient(145deg, rgba(226, 232, 240, 0.22) 0%, rgba(148, 163, 184, 0.04) 40%, rgba(2, 6, 12, 0.65) 100%),
        linear-gradient(135deg, transparent 42%, rgba(203, 213, 225, 0.14) 49% 51%, transparent 58%);
    }

    .cor-4 {
      background-color: #009fb3 !important;
      background-image:
        linear-gradient(145deg, rgba(224, 252, 255, 0.34) 0%, rgba(255, 255, 255, 0.04) 44%, rgba(8, 51, 68, 0.44) 100%),
        radial-gradient(circle at 50% 50%, transparent 32%, rgba(207, 250, 254, 0.22) 35% 42%, transparent 45%);
    }

    .tile-placed.cor-0,
    .tile-expositor.cor-0,
    .tile-centro.cor-0,
    .parede-assentada.cor-0 {
      border-color: rgba(147, 197, 253, 0.65);
    }

    .tile-placed.cor-3,
    .tile-expositor.cor-3,
    .tile-centro.cor-3,
    .parede-assentada.cor-3 {
      border-color: rgba(203, 213, 225, 0.64);
      box-shadow:
        inset 0 1px 1px rgba(255, 255, 255, 0.32),
        inset 0 -2px 3px rgba(0, 0, 0, 0.65),
        0 3px 7px rgba(0, 0, 0, 0.65);
    }

    .azul-app {
      max-width: 1440px;
      margin: 0 auto;
      width: 100%;
      min-height: calc(100vh - 1.75rem);
      display: flex;
      flex-direction: column;
    }

    /* Cabeçalho com título, placar e ações */
    .azul-header {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem 1rem;
      background: linear-gradient(180deg, rgba(18, 26, 43, 0.94) 0%, rgba(12, 17, 29, 0.96) 100%);
      border: 1px solid var(--borda-suave);
      border-radius: 12px;
      padding: 0.5rem 0.9rem;
      margin-bottom: 0.5rem;
      box-shadow:
        0 6px 20px rgba(0, 0, 0, 0.45),
        inset 0 1px 0 rgba(237, 213, 154, 0.1);
    }

    .azul-brand {
      display: flex;
      align-items: center;
      gap: 0.6rem;
    }

    .azul-brand-crest {
      width: 34px;
      height: 34px;
      border-radius: 50%;
      object-fit: cover;
      border: 1.5px solid var(--borda-madeira);
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.55);
      flex-shrink: 0;
    }

    .azul-title {
      font-family: var(--font-display);
      font-size: 1.35rem;
      font-weight: 800;
      letter-spacing: 0.12em;
      color: var(--ouro);
      line-height: 1.1;
      text-shadow: 0 1px 2px rgba(0, 0, 0, 0.65);
    }

    .azul-subtitle {
      font-size: 0.8rem;
      font-weight: 600;
      color: var(--ink-muted);
      letter-spacing: 0.02em;
    }

    .azul-scoreboard {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.5rem;
    }

    .scoreboard-actions {
      display: inline-flex;
      align-items: center;
      gap: 0.5rem;
    }

    .score-pts {
      flex-shrink: 0;
    }

    .score-pill {
      display: inline-flex;
      align-items: center;
      gap: 0.45rem;
      padding: 0.3rem 0.75rem;
      border-radius: 999px;
      background: linear-gradient(180deg, #182134 0%, #111827 100%);
      border: 1px solid var(--borda-suave);
      font-size: 0.84rem;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      color: var(--ink);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
    }

    .score-dot {
      width: 10px;
      height: 10px;
      border-radius: 50%;
      border: 1px solid rgba(255, 255, 255, 0.35);
      flex-shrink: 0;
    }

    /* Botões com material coerente: metal envelhecido / esmalte cobalto */
    .azul-btn {
      background: linear-gradient(180deg, #1a2336 0%, #111726 100%);
      color: var(--ink);
      border: 1px solid rgba(168, 131, 66, 0.52);
      border-radius: 8px;
      padding: 0.45rem 0.95rem;
      font-family: var(--font-ui);
      font-size: 0.86rem;
      font-weight: 700;
      letter-spacing: 0.01em;
      cursor: pointer;
      min-height: 40px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 0.4rem;
      text-decoration: none;
      box-shadow:
        inset 0 1px 0 rgba(237, 213, 154, 0.14),
        0 2px 6px rgba(0, 0, 0, 0.42);
      transition: background-color 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease, transform 0.12s ease;
    }

    .azul-btn:hover {
      background: linear-gradient(180deg, #222d44 0%, #161f33 100%);
      border-color: var(--ouro);
      box-shadow:
        inset 0 1px 0 rgba(237, 213, 154, 0.24),
        0 4px 12px rgba(0, 0, 0, 0.55);
    }

    .azul-btn:active {
      transform: translateY(1px);
    }

    .azul-btn.is-primary {
      background: linear-gradient(180deg, #1c5da6 0%, #113e73 100%);
      border-color: #5492d8;
      color: #ffffff;
      box-shadow:
        inset 0 1px 0 rgba(191, 219, 254, 0.3),
        0 3px 10px rgba(0, 0, 0, 0.52);
    }

    .azul-btn.is-primary:hover {
      background: linear-gradient(180deg, #226bbd 0%, #154b8a 100%);
      border-color: #7ab3f0;
    }

    .azul-btn.is-whatsapp {
      background: linear-gradient(180deg, #157a42 0%, #0e552e 100%);
      border-color: #34b56d;
      color: #ffffff;
      box-shadow:
        inset 0 1px 0 rgba(167, 243, 208, 0.24),
        0 3px 10px rgba(0, 0, 0, 0.5);
    }

    .azul-btn.is-whatsapp:hover {
      background: linear-gradient(180deg, #198c4d 0%, #116637 100%);
      border-color: #4ade80;
    }

    .azul-btn.is-gold {
      background: linear-gradient(180deg, #cfa756 0%, #9f792e 100%);
      border-color: #e6c87e;
      color: #0b0e15;
      box-shadow:
        inset 0 1px 0 rgba(255, 245, 214, 0.42),
        0 3px 10px rgba(0, 0, 0, 0.5);
    }

    .azul-btn.is-gold:hover {
      background: linear-gradient(180deg, #dbb565 0%, #b08736 100%);
      border-color: #f2da99;
    }

    .azul-btn:focus-visible {
      outline: 2px solid var(--focus-ring);
      outline-offset: 2px;
    }

    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      padding: 0;
      margin: -1px;
      overflow: hidden;
      clip: rect(0, 0, 0, 0);
      white-space: nowrap;
      border: 0;
    }

    /* Tela inicial e sala de espera */
    .home-shell {
      min-height: calc(100vh - 2rem);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 0.75rem 0;
      background:
        radial-gradient(circle at 50% 44%, rgba(21, 101, 192, 0.16) 0%, rgba(168, 131, 66, 0.06) 36%, transparent 66%);
    }

    .home-card {
      width: 100%;
      max-width: 520px;
      background: linear-gradient(175deg, rgba(16, 23, 38, 0.94) 0%, rgba(9, 13, 23, 0.97) 100%);
      border: 1px solid var(--borda-suave);
      border-radius: 16px;
      padding: 1.5rem 1.65rem;
      box-shadow:
        0 22px 54px rgba(0, 0, 0, 0.68),
        inset 0 1px 0 rgba(237, 213, 154, 0.14);
      display: flex;
      flex-direction: column;
      gap: 0.95rem;
    }

    .home-card.is-dark {
      max-width: 540px;
      background:
        radial-gradient(circle at 50% 24%, rgba(18, 36, 68, 0.34) 0%, rgba(10, 14, 24, 0.92) 62%, rgba(7, 10, 18, 0.97) 100%);
      border: 1px solid rgba(168, 131, 66, 0.38);
      color: var(--ink);
      box-shadow:
        0 24px 60px rgba(0, 0, 0, 0.72),
        0 0 0 1px rgba(21, 101, 192, 0.12),
        inset 0 1px 0 rgba(237, 213, 154, 0.16);
    }

    .home-logo-wrap {
      position: relative;
      display: flex;
      justify-content: center;
      align-items: center;
      width: 100%;
      padding: 0.15rem 0;
      background:
        radial-gradient(circle at 50% 45%, rgba(21, 101, 192, 0.18) 0%, rgba(223, 192, 122, 0.08) 40%, transparent 72%);
    }

    .home-logo {
      display: block;
      width: min(100%, 380px);
      max-height: 410px;
      height: auto;
      object-fit: contain;
      mix-blend-mode: lighten;
      -webkit-mask-image: radial-gradient(ellipse 84% 86% at 50% 48%, #000 62%, rgba(0, 0, 0, 0.72) 82%, transparent 99%);
      mask-image: radial-gradient(ellipse 84% 86% at 50% 48%, #000 62%, rgba(0, 0, 0, 0.72) 82%, transparent 99%);
    }

    .home-crest {
      width: 78px;
      height: 78px;
      border-radius: 50%;
      object-fit: cover;
      border: 1.5px solid var(--borda-madeira);
      box-shadow:
        0 6px 20px rgba(0, 0, 0, 0.65),
        0 0 0 4px rgba(168, 131, 66, 0.12);
    }

    .home-header {
      display: flex;
      flex-direction: column;
      align-items: center;
      text-align: center;
      gap: 0.45rem;
    }

    .home-title {
      font-family: var(--font-display);
      font-size: 2.15rem;
      font-weight: 900;
      letter-spacing: 0.14em;
      color: var(--ouro);
      line-height: 1;
      text-shadow: 0 2px 6px rgba(0, 0, 0, 0.7);
    }

    .home-tile-strip {
      display: flex;
      gap: 6px;
      margin-top: 0.2rem;
    }

    .home-tile-dot {
      width: 18px;
      height: 18px;
      border-radius: 4px;
      border: 1.5px solid rgba(241, 232, 214, 0.35);
    }

    .home-field {
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
    }

    .home-label {
      font-size: 0.84rem;
      font-weight: 700;
      letter-spacing: 0.02em;
      color: var(--ink);
    }

    .azul-input {
      width: 100%;
      min-height: 44px;
      padding: 0.5rem 0.8rem;
      border-radius: 8px;
      border: 1px solid var(--borda-suave);
      background-color: var(--bg-slot);
      color: var(--ink);
      font-family: var(--font-ui);
      font-size: 0.95rem;
      font-weight: 600;
      box-shadow: inset 0 2px 5px rgba(0, 0, 0, 0.48);
      transition: border-color 0.15s ease, box-shadow 0.15s ease;
    }

    .azul-input::placeholder {
      color: #9e917b;
    }

    .azul-input:focus-visible {
      outline: 2px solid var(--focus-ring);
      border-color: var(--focus-ring);
      outline-offset: 1px;
    }

    .home-actions {
      display: flex;
      flex-direction: column;
      gap: 0.65rem;
    }

    .home-divider {
      border-top: 1px solid rgba(168, 131, 66, 0.28);
      padding-top: 0.85rem;
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
    }

    .home-join-row {
      display: flex;
      gap: 0.5rem;
      align-items: stretch;
    }

    .home-join-row .azul-input {
      flex: 1;
      text-transform: uppercase;
      letter-spacing: 0.14em;
      font-variant-numeric: tabular-nums;
    }

    .azul-alert {
      background-color: rgba(48, 16, 20, 0.92);
      border: 1px solid #dc2626;
      color: #fecaca;
      border-radius: 10px;
      padding: 0.65rem 0.85rem;
      font-size: 0.85rem;
      font-weight: 700;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem;
    }

    .azul-alert.is-info {
      background-color: rgba(14, 30, 56, 0.92);
      border-color: #3b82f6;
      color: #dbeafe;
    }

    .home-rules {
      background-color: rgba(15, 21, 35, 0.88);
      border: 1px solid var(--borda-suave);
      border-radius: 10px;
      padding: 0.8rem 0.95rem;
      font-size: 0.85rem;
      color: var(--ink);
      line-height: 1.5;
    }

    .home-rules strong {
      color: var(--ouro);
    }

    .home-rules ul {
      margin: 0.4rem 0 0 1.15rem;
      list-style: disc;
    }

    .lobby-code-box {
      background: linear-gradient(180deg, rgba(21, 28, 45, 0.95) 0%, rgba(14, 19, 32, 0.98) 100%);
      border: 1.5px dashed var(--borda-madeira);
      border-radius: 12px;
      padding: 0.95rem;
      text-align: center;
      box-shadow: inset 0 2px 8px rgba(0, 0, 0, 0.5);
    }

    .lobby-code {
      font-family: var(--font-display);
      font-size: 2.1rem;
      font-weight: 900;
      letter-spacing: 0.22em;
      font-variant-numeric: tabular-nums;
      color: var(--ouro-brilho);
      margin-top: 0.2rem;
    }

    .lobby-link-box {
      background-color: var(--bg-slot);
      border: 1px solid var(--borda-suave);
      border-radius: 8px;
      padding: 0.55rem 0.75rem;
      font-size: 0.8rem;
      color: var(--ink-muted);
      word-break: break-all;
    }

    .lobby-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
    }

    .lobby-actions .azul-btn {
      flex: 1 1 180px;
    }

    .lobby-status {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 0.6rem;
      font-weight: 700;
      color: var(--ink);
      padding: 0.35rem 0;
    }

    /* Trilha de pontuação discreta 0..100 */
    .azul-track-wrap {
      background: rgba(12, 17, 29, 0.82);
      border: 1px solid rgba(168, 131, 66, 0.24);
      border-radius: 10px;
      padding: 0.32rem 0.5rem;
      margin-bottom: 0.45rem;
    }

    .azul-track-wrap.is-collapsed {
      display: none;
    }

    .azul-track-grid {
      display: grid;
      grid-template-columns: repeat(51, minmax(0, 1fr));
      gap: 2px;
    }

    .track-cell {
      height: 18px;
      border: 1px solid rgba(48, 58, 82, 0.65);
      border-radius: 2px;
      background-color: rgba(19, 26, 41, 0.85);
      color: #9e917b;
      font-size: 0.62rem;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      display: flex;
      align-items: center;
      justify-content: center;
      user-select: none;
      line-height: 1;
    }

    .track-cell.is-milestone {
      background-color: rgba(30, 38, 56, 0.95);
      border-color: rgba(168, 131, 66, 0.55);
      color: var(--ouro);
    }

    .track-cell.is-human {
      background-color: var(--cor-humano);
      border-color: #60a5fa;
      color: #ffffff;
    }

    .track-cell.is-pc {
      background-color: var(--cor-pc);
      border-color: #4ade80;
      color: #ffffff;
    }

    .track-cell.is-tie {
      background: linear-gradient(135deg, var(--cor-humano) 50%, var(--cor-pc) 50%);
      border-color: var(--ouro);
      color: #ffffff;
      text-shadow: 0 1px 2px rgba(0, 0, 0, 0.85);
    }

    /* Barra de status */
    .azul-status-bar {
      background: linear-gradient(180deg, rgba(18, 26, 43, 0.92) 0%, rgba(12, 17, 29, 0.95) 100%);
      border: 1px solid rgba(168, 131, 66, 0.45);
      border-radius: 10px;
      padding: 0.42rem 0.9rem;
      margin-bottom: 0.65rem;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: center;
      gap: 0.5rem 0.85rem;
      text-align: center;
      font-weight: 700;
      color: var(--ink);
      font-size: 0.88rem;
      box-shadow: 0 4px 14px rgba(0, 0, 0, 0.35);
    }

    /* Layout principal: arena à esquerda e coluna de tabuleiros à direita */
    .azul-board-grid {
      display: grid;
      grid-template-columns: auto minmax(420px, 590px);
      justify-content: center;
      gap: 1.75rem;
      align-items: center;
      margin: auto 0;
      padding: 0.35rem 0;
    }

    .board-column {
      display: flex;
      flex-direction: column;
      gap: 0.7rem;
      min-width: 0;
    }

    .turn-pill {
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
      padding: 0.24rem 0.7rem;
      border-radius: 999px;
      font-size: 0.8rem;
      font-weight: 800;
      background: linear-gradient(180deg, #1b5ea8 0%, #124076 100%);
      border: 1px solid #60a5fa;
      color: #ffffff;
    }

    .turn-pill.is-opponent {
      background: linear-gradient(180deg, #15803d 0%, #0f5c2c 100%);
      border-color: #4ade80;
    }

    .round-meta {
      font-size: 0.8rem;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      color: var(--ink-muted);
    }

    .opponent-summary {
      background: linear-gradient(180deg, rgba(18, 26, 43, 0.94) 0%, rgba(12, 17, 29, 0.96) 100%);
      border: 1px solid var(--borda-suave);
      border-radius: 12px;
      padding: 0.6rem 0.85rem;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.55rem 0.85rem;
      box-shadow:
        0 6px 16px rgba(0, 0, 0, 0.4),
        inset 0 1px 0 rgba(237, 213, 154, 0.08);
    }

    .opponent-info {
      display: flex;
      flex-direction: column;
      gap: 0.2rem;
    }

    .opponent-name {
      font-family: var(--font-display);
      font-size: 0.95rem;
      font-weight: 800;
      color: var(--ouro);
      letter-spacing: 0.03em;
    }

    .opponent-stats {
      font-size: 0.78rem;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
      color: var(--ink-muted);
    }

    .mini-wall {
      display: grid;
      grid-template-columns: repeat(5, 14px);
      gap: 2px;
      padding: 4px;
      background-color: var(--bg-slot);
      border: 1px solid var(--borda-suave);
      border-radius: 6px;
      box-shadow: inset 0 2px 4px rgba(0, 0, 0, 0.5);
    }

    .mini-wall-cell {
      width: 14px;
      height: 14px;
      border-radius: 2px;
      opacity: 0.24;
      border: 1px solid rgba(223, 192, 122, 0.25);
    }

    .mini-wall-cell.cor-3 {
      border-color: rgba(203, 213, 225, 0.42);
      opacity: 0.42;
    }

    .mini-wall-cell.is-filled {
      opacity: 1;
      border: 1px solid var(--ouro);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.35);
    }

    .perspective-banner {
      background: linear-gradient(180deg, rgba(34, 28, 16, 0.95) 0%, rgba(22, 18, 10, 0.98) 100%);
      border: 1px solid var(--borda-madeira);
      border-radius: 10px;
      padding: 0.5rem 0.8rem;
      font-size: 0.82rem;
      font-weight: 800;
      color: var(--ouro-brilho);
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.5rem;
    }

    .endgame-card {
      background: linear-gradient(175deg, rgba(18, 26, 43, 0.96) 0%, rgba(10, 14, 24, 0.98) 100%);
      border: 1.5px solid var(--borda-madeira);
      border-radius: 12px;
      padding: 0.9rem 1.1rem;
      margin-bottom: 0.65rem;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 0.55rem;
      text-align: center;
      box-shadow:
        0 12px 32px rgba(0, 0, 0, 0.6),
        inset 0 1px 0 rgba(237, 213, 154, 0.16);
    }

    .endgame-title {
      font-family: var(--font-display);
      font-size: 1.25rem;
      font-weight: 900;
      color: var(--ouro);
      letter-spacing: 0.04em;
    }

    .endgame-actions {
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: 0.5rem;
    }

    /* Arena dos expositores e centro */
    .expositor-wrap {
      display: flex;
      justify-content: center;
      align-items: center;
      padding: 0.5rem;
      background: radial-gradient(circle at 50% 50%, rgba(21, 101, 192, 0.1) 0%, transparent 72%);
      border-radius: 50%;
    }

    .arena-circular {
      position: relative;
      width: 440px;
      height: 440px;
      flex-shrink: 0;
    }

    .centro-mesa {
      position: absolute;
      left: 50%;
      top: 50%;
      transform: translate(-50%, -50%);
      width: 150px;
      height: 150px;
      border-radius: 50%;
      border: 1.5px dashed rgba(168, 131, 66, 0.65);
      background: radial-gradient(circle at 50% 45%, #111828 0%, #090d16 78%, #060910 100%);
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      align-items: center;
      align-content: center;
      gap: 5px;
      padding: 12px;
      box-shadow:
        inset 0 4px 14px rgba(0, 0, 0, 0.78),
        0 0 0 4px rgba(168, 131, 66, 0.08);
    }

    .disco-expositor {
      position: absolute;
      transform: translate(-50%, -50%);
      width: 128px;
      height: 128px;
      border-radius: 50%;
      border: 1.5px solid var(--borda-madeira);
      background: radial-gradient(circle at 35% 28%, #212b40 0%, #131926 70%, #0d121c 100%);
      padding: 10px;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 5px;
      box-shadow:
        0 10px 24px rgba(0, 0, 0, 0.62),
        inset 0 0 0 3px rgba(168, 131, 66, 0.12),
        inset 0 2px 5px rgba(255, 255, 255, 0.08);
    }

    .disco-row {
      display: flex;
      gap: 5px;
    }

    .token-primeiro {
      width: 38px;
      height: 38px;
      border-radius: 50%;
      background: radial-gradient(circle at 35% 30%, #faf3e3 0%, #e4d4b4 75%, #c5b089 100%);
      border: 2px solid var(--borda-madeira);
      box-shadow:
        inset 0 1px 0 rgba(255, 255, 255, 0.6),
        0 3px 8px rgba(0, 0, 0, 0.55);
      display: flex;
      align-items: center;
      justify-content: center;
      font-family: var(--font-display);
      font-size: 0.92rem;
      font-weight: 900;
      color: #0b0e14;
      flex-shrink: 0;
    }

    .tile-expositor {
      width: 36px;
      height: 36px;
      border-radius: 6px;
      border: 1.5px solid rgba(255, 255, 255, 0.28);
      box-shadow:
        inset 0 1px 1px rgba(255, 255, 255, 0.44),
        inset 0 -2px 3px rgba(0, 0, 0, 0.4),
        0 3px 6px rgba(0, 0, 0, 0.5);
      cursor: pointer;
      transition: transform 0.14s ease, box-shadow 0.14s ease;
    }

    .tile-centro {
      width: 28px;
      height: 28px;
      border-radius: 5px;
      border: 1.5px solid rgba(255, 255, 255, 0.28);
      box-shadow:
        inset 0 1px 1px rgba(255, 255, 255, 0.42),
        inset 0 -2px 3px rgba(0, 0, 0, 0.4),
        0 2px 5px rgba(0, 0, 0, 0.5);
      cursor: pointer;
      transition: transform 0.14s ease, box-shadow 0.14s ease;
    }

    .tile-expositor:hover, .tile-centro:hover {
      transform: scale(1.08);
    }

    .tile-expositor:focus-visible,
    .tile-centro:focus-visible,
    .is-clickable:focus-visible {
      outline: 3px solid var(--focus-ring);
      outline-offset: 2px;
    }

    .tile-selecionado {
      outline: 3px solid #facc15;
      outline-offset: 2px;
      box-shadow:
        0 0 0 1px #060913,
        0 6px 16px rgba(0, 0, 0, 0.7);
      transform: scale(1.1);
    }

    /* Cartão do tabuleiro individual */
    .board-card {
      background: linear-gradient(175deg, rgba(17, 24, 40, 0.95) 0%, rgba(11, 16, 28, 0.98) 100%);
      border: 1px solid var(--borda-suave);
      border-radius: 14px;
      padding: 0.85rem 1rem;
      box-shadow:
        0 12px 30px rgba(0, 0, 0, 0.55),
        inset 0 1px 0 rgba(237, 213, 154, 0.12);
    }

    .board-card.is-active {
      border-color: rgba(96, 165, 250, 0.75);
      box-shadow:
        0 14px 34px rgba(0, 0, 0, 0.65),
        inset 0 1px 0 rgba(147, 197, 253, 0.18);
    }

    .board-title {
      font-family: var(--font-display);
      font-weight: 800;
      font-size: 1.08rem;
      letter-spacing: 0.05em;
      color: var(--ouro);
      text-align: center;
      margin-bottom: 0.55rem;
    }

    .board-sections {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 0.75rem;
      align-items: start;
    }

    .board-half {
      display: flex;
      flex-direction: column;
      align-items: center;
    }

    .board-half.with-divider {
      border-right: 1px solid rgba(168, 131, 66, 0.28);
      padding-right: 0.75rem;
    }

    .section-label {
      font-size: 0.72rem;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.1em;
      color: var(--ink-muted);
      margin-bottom: 0.42rem;
    }

    .ladrilho-cols {
      display: flex;
      gap: 5px;
      justify-content: center;
    }

    .ladrilho-col {
      display: flex;
      flex-direction: column-reverse;
      align-items: center;
      gap: 5px;
    }

    .board-slot {
      width: 35px;
      height: 35px;
      border-radius: 5px;
      box-sizing: border-box;
    }

    .tile-empty {
      background-color: #101624;
      border: 1px solid rgba(168, 131, 66, 0.3);
      box-shadow: inset 0 2px 5px rgba(0, 0, 0, 0.65);
    }

    .tile-placed {
      border: 1.5px solid rgba(255, 255, 255, 0.28);
      box-shadow:
        inset 0 1px 1px rgba(255, 255, 255, 0.42),
        inset 0 -2px 3px rgba(0, 0, 0, 0.4),
        0 2px 5px rgba(0, 0, 0, 0.5);
    }

    /* Parede fantasma como entalhe/rebaixo elegante */
    .parede-fantasma {
      opacity: 0.24;
      border: 1px solid rgba(168, 131, 66, 0.35);
      box-shadow: inset 0 2px 5px rgba(0, 0, 0, 0.72);
    }

    .parede-fantasma.cor-3 {
      opacity: 0.42;
      border-color: rgba(203, 213, 225, 0.38);
    }

    .parede-assentada {
      opacity: 1;
      border: 2px solid var(--ouro-brilho);
      box-shadow:
        inset 0 1px 1px rgba(255, 255, 255, 0.48),
        inset 0 -2px 3px rgba(0, 0, 0, 0.4),
        0 3px 8px rgba(0, 0, 0, 0.62);
    }

    .is-clickable {
      cursor: pointer;
    }

    .is-clickable:hover {
      outline: 2px solid var(--focus-ring);
    }

    .mobile-turn-pill,
    .mobile-adv-btn {
      display: none;
    }

    /* Linha do piso / penalidades */
    .piso-wrap {
      border-top: 1px solid rgba(168, 131, 66, 0.28);
      padding-top: 0.55rem;
      margin-top: 0.65rem;
      display: flex;
      flex-direction: column;
      align-items: center;
    }

    .piso-slots {
      display: flex;
      justify-content: center;
      gap: 6px;
      flex-wrap: wrap;
    }

    .piso-col {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 3px;
    }

    .piso-label {
      font-size: 0.72rem;
      font-weight: 800;
      font-variant-numeric: tabular-nums;
      color: var(--ink-muted);
    }

    .piso-slot {
      width: 34px;
      height: 34px;
      border-radius: 5px;
      border: 1.5px dashed rgba(239, 68, 68, 0.72);
      background-color: #101624;
      box-shadow: inset 0 2px 5px rgba(0, 0, 0, 0.65);
      display: flex;
      align-items: center;
      justify-content: center;
      font-family: var(--font-display);
      font-size: 0.78rem;
      font-weight: 800;
      color: var(--ink);
    }

    .piso-slot.is-primeiro {
      background: radial-gradient(circle at 35% 30%, #faf3e3 0%, #e4d4b4 75%, #c5b089 100%);
      border: 2px solid var(--borda-madeira);
      color: #0b0e14;
    }

    /* Tablet / desktop estreito */
    @media (max-width: 1279px) {
      .azul-track-grid {
        grid-template-columns: repeat(26, minmax(0, 1fr));
      }

      .arena-circular {
        width: 384px;
        height: 384px;
      }

      .centro-mesa {
        width: 132px;
        height: 132px;
      }

      .disco-expositor {
        width: 114px;
        height: 114px;
        padding: 8px;
        gap: 4px;
      }

      .tile-expositor {
        width: 32px;
        height: 32px;
      }

      .tile-centro {
        width: 26px;
        height: 26px;
      }

      .azul-board-grid {
        grid-template-columns: auto minmax(340px, 520px);
        gap: 1rem;
      }

      .board-slot {
        width: 30px;
        height: 30px;
      }

      .piso-slot {
        width: 30px;
        height: 30px;
      }
    }

    @media (max-width: 1024px) {
      .azul-app {
        min-height: 0;
      }

      .azul-board-grid {
        grid-template-columns: 1fr;
        margin: 0;
      }
    }

    @media (max-width: 840px) {
      .board-card {
        padding: 0.55rem;
      }

      .board-sections {
        gap: 0.35rem;
      }

      .board-half.with-divider {
        padding-right: 0.35rem;
      }

      .ladrilho-cols {
        gap: 2px;
      }

      .board-slot {
        width: 24px;
        height: 24px;
      }

      .piso-slot {
        width: 26px;
        height: 26px;
      }
    }

    /* Mobile (ex.: 390x844): fluidez sobre enfeite, sem gradientes/sombras/SVG pesado */
    @media (max-width: 640px) {
      body {
        padding: 0 0.5rem 1rem;
        background-image: none;
      }

      /* Azulejos sólidos e sem sombras para scroll fluido em aparelho médio */
      .cor-0, .cor-1, .cor-2, .cor-3, .cor-4 {
        background-image: none;
      }

      .azul-btn, .azul-input, .tile-expositor, .tile-centro {
        transition: none;
      }

      .disco-expositor {
        background: #151c2c;
      }

      .centro-mesa {
        background: #0c111d;
      }

      .token-primeiro,
      .piso-slot.is-primeiro {
        background: #e8d8b9;
      }

      .board-card,
      .board-card.is-active,
      .opponent-summary,
      .home-card.is-dark {
        background: #111726;
      }

      .azul-header,
      .azul-status-bar,
      .opponent-summary,
      .board-card,
      .board-card.is-active,
      .disco-expositor,
      .centro-mesa,
      .home-card.is-dark,
      .azul-btn,
      .tile-expositor,
      .tile-centro,
      .tile-placed,
      .parede-assentada,
      .tile-placed.cor-3,
      .tile-expositor.cor-3,
      .tile-centro.cor-3,
      .parede-assentada.cor-3,
      .token-primeiro,
      .piso-slot.is-primeiro,
      .tile-empty,
      .parede-fantasma,
      .piso-slot,
      .mini-wall,
      .mini-wall-cell.is-filled,
      .lobby-code-box {
        box-shadow: none;
      }

      /* Tela inicial e sala de espera ajustadas para 390x844 */
      .home-shell {
        min-height: calc(100dvh - 1rem);
        padding: 0.25rem 0;
        background: none;
      }

      .home-card.is-dark {
        padding: 0.85rem 0.9rem;
        gap: 0.6rem;
        border-radius: 14px;
      }

      .home-logo-wrap {
        padding: 0;
        background: none;
      }

      .home-logo {
        width: min(100%, 250px);
        max-height: 265px;
      }

      .home-crest {
        width: 56px;
        height: 56px;
      }

      .home-title {
        font-size: 1.75rem;
      }

      .home-actions {
        gap: 0.45rem;
      }

      .home-divider {
        padding-top: 0.6rem;
        gap: 0.4rem;
      }

      .home-rules {
        padding-top: 0.55rem;
      }

      .lobby-code-box {
        padding: 0.6rem;
      }

      .lobby-code {
        font-size: 1.65rem;
      }

      /* Cabeçalho compacto sticky em 2 linhas no mobile (placares + turno / ações), camada própria */
      .azul-header {
        position: sticky;
        top: 0;
        z-index: 30;
        background: #0d1322;
        border-radius: 0 0 10px 10px;
        padding: 0.4rem 0.5rem;
        margin: 0 -0.5rem 0.5rem;
        gap: 0.35rem;
        flex-wrap: nowrap;
        transform: translateZ(0);
        contain: layout style;
      }

      .azul-brand {
        display: none;
      }

      .azul-scoreboard {
        width: 100%;
        justify-content: flex-start;
        align-items: center;
        gap: 0.4rem 0.35rem;
        flex-wrap: wrap;
        min-width: 0;
      }

      .score-pill {
        padding: 0.22rem 0.5rem;
        font-size: 0.76rem;
        gap: 0.28rem;
        min-width: 0;
        flex: 0 1 auto;
        white-space: nowrap;
      }

      .score-name {
        min-width: 0;
        max-width: 82px;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }

      .score-pts-unit {
        display: none;
      }

      .mobile-turn-pill {
        display: inline-block;
        margin-left: auto;
        max-width: 108px;
        min-width: 0;
        flex-shrink: 1;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
        padding: 0.22rem 0.55rem;
        font-size: 0.72rem;
        line-height: 1.3;
        vertical-align: middle;
      }

      .mobile-adv-btn {
        display: inline-flex;
      }

      .scoreboard-actions {
        flex-basis: 100%;
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 0.5rem;
      }

      .azul-btn {
        min-height: 40px;
        padding: 0.35rem 0.65rem;
      }

      .azul-header .azul-btn {
        min-height: 40px;
        padding: 0.25rem 0.45rem;
        font-size: 0.76rem;
        width: 100%;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
      }

      .azul-status-bar {
        background: #0d1322;
        padding: 0.4rem 0.55rem;
        margin-bottom: 0.5rem;
        font-size: 0.76rem;
        gap: 0.25rem 0.5rem;
      }

      .azul-status-bar .turn-pill {
        display: none;
      }

      .azul-track-grid {
        grid-template-columns: repeat(11, minmax(0, 1fr));
      }

      .azul-board-grid {
        grid-template-columns: 1fr;
        gap: 0.65rem;
        padding: 0;
      }

      /* Mesa compacta em grade 3x2 com alvos >= 40px e ritmo uniforme */
      .expositor-wrap {
        padding: 0;
        background: none;
        border-radius: 0;
      }

      .arena-circular {
        width: 100%;
        height: auto;
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 0.5rem;
        justify-items: center;
        align-items: center;
      }

      .centro-mesa {
        position: static;
        transform: none;
        order: 6;
        width: 100%;
        min-height: 112px;
        height: auto;
        border-radius: 16px;
        padding: 6px;
        gap: 5px;
      }

      .disco-expositor {
        position: static;
        transform: none;
        width: min(114px, 100%);
        height: auto;
        aspect-ratio: 1;
        padding: 6px;
        gap: 4px;
      }

      .disco-row {
        gap: 4px;
      }

      .tile-expositor {
        width: clamp(40px, 10.5vw, 42px);
        height: clamp(40px, 10.5vw, 42px);
      }

      .tile-centro, .token-primeiro {
        width: 40px;
        height: 40px;
      }

      /* Tabuleiro do jogador primeiro; resumo do adversário abaixo */
      .board-column {
        gap: 0.65rem;
      }

      .perspective-banner {
        order: 0;
      }

      .board-card {
        order: 1;
        padding: 0.6rem 0.45rem;
      }

      .opponent-summary {
        order: 2;
        padding: 0.5rem 0.6rem;
      }

      .board-sections {
        grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
        gap: 0.25rem;
      }

      .board-half.with-divider {
        padding-right: 0.25rem;
      }

      .ladrilho-cols {
        gap: 2px;
      }

      .ladrilho-col {
        gap: 3px;
      }

      /* Alvos de toque >= 40px de altura e largura máxima sem estourar 390px */
      .board-slot {
        width: 33px;
        height: 40px;
      }

      .piso-slot {
        width: 40px;
        height: 40px;
      }
    }

    @media (prefers-reduced-motion: reduce) {
      .azul-spinner {
        animation: none;
        border-top-color: #3b82f6;
        border-right-color: var(--ouro);
      }

      .tile-expositor, .tile-centro, .azul-btn, .azul-input {
        transition: none;
      }
    }
  </style>
</head>
<body>
<div id="loading-screen">
  <div class="loading-card">
    <div class="azul-spinner" aria-hidden="true"></div>
    <div class="azul-title">AZUL</div>
    <p class="azul-subtitle" style="margin-top: 0.35rem;">Carregando tabuleiro...</p>
  </div>
</div>
<brython-options debug="1" pythonpath="/ libbr"></brython-options>
<script type="text/python" src="gui.py">
</script>
</body>

</html>'''


class MyServer:
    """Servidor HTTP baseado em Bottle para servir a interface e os módulos Python ao Brython."""

    def __init__(self):
        """Inicializa a aplicação Bottle e registra todas as rotas."""
        self.HOME_PAGE = BODY
        self.app = Bottle()
        self.init_routes()

    def init_routes(self):
        """Registra os endpoints da página inicial, módulos Python e favicon."""
        @self.app.route('/')
        def hello():
            return BODY

        @self.app.route('/gui.py')
        def send_static():
            return static_file("gui.py", root=".", mimetype="text/python")

        @self.app.route('/ctl.py')
        def send_ctl():
            return static_file("ctl.py", root=".", mimetype="text/python")

        @self.app.route('/favicon.ico')
        def send_favicon():
            return static_file("favicon.ico", root=".", mimetype="image/x-icon")

        @self.app.route('/logo-azul.webp')
        def send_logo():
            return static_file("logo-azul.webp", root=".", mimetype="image/webp")

        @self.app.route('/brasao-azul.webp')
        def send_brasao():
            return static_file("brasao-azul.webp", root=".", mimetype="image/webp")

        @self.app.route('/brasao-azul-192.png')
        def send_brasao_png():
            return static_file("brasao-azul-192.png", root=".", mimetype="image/png")

    def run(self):
        """Inicia o servidor web local na porta ``8080``."""
        run(self.app, host='0.0.0.0', port=8080)


if __name__ == "__main__":
    server = MyServer()
    server.run()
