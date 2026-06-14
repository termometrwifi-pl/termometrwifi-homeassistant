/*! TermometrWifi — LOKALNA karta kotła CO (piec) dla Home Assistant.
 *  type: custom:termometrwifi-piec-local-card
 *
 *  Wygląd 1:1 jak karta chmurowa — używa TEGO SAMEGO widgetu (widget-piec.js).
 *  RÓŻNICA: dane i sterowanie idą wyłącznie przez LOKALNY broker MQTT (broker 2 firmware piecv2),
 *  bez backendu termometrwifi.pl.
 *
 *  Dane (odczyt):   subskrypcja MQTT `piec/status` (pełny JSON ze stanem) + `piec/availability`
 *                   (online/offline) — przez HA WebSocket `mqtt/subscribe`. JSON jest mapowany na
 *                   wirtualne topiki widgetu (sn/<suffix>) zgodne z firmware split-topics.
 *  Sterowanie (zapis): widget publikuje sn/cmd/<sub> → usługa `mqtt.publish` na `piec/cmd/<sub>`.
 *
 *  Wymaga: skonfigurowanej integracji MQTT w HA wskazującej na ten sam lokalny broker, na który
 *          firmware pieca publikuje jako "Broker 2 (HA)".
 *
 *  Konfiguracja YAML:
 *    type: custom:termometrwifi-piec-local-card
 *    status_topic: piec/status          # opcjonalnie (domyślnie piec/status)
 *    availability_topic: piec/availability  # opcjonalnie
 *    cmd_prefix: piec/cmd               # opcjonalnie (prefiks komend)
 *    accent_color: "#F97316"            # opcjonalnie
 *    title: Kocioł CO                   # opcjonalnie
 *    history_size: 60                   # opcjonalnie
 */
(function () {
  "use strict";

  const DOMAIN = "termometrwifi";
  const CARD_VERSION = "0.1.0";

  // Mapowanie pól JSON (piec/status z firmware, broker 2) → sufiks wirtualnego topiku widgetu.
  // Sufiksy są identyczne ze split-topics brokera 1 (DEF w widget-piec.js), więc widget działa 1:1.
  const FIELD_TO_SUFFIX = {
    wifi_rssi: "wifi/rssi",
    t_piec: "temp/piec",
    t_co: "temp/co",
    t_cwu: "temp/cwu",
    t_zew: "temp/zew",
    t_spaliny: "temp/spaliny",
    fire_present: "fire/present",
    fan_pct: "fan/pct",
    pompa_co: "relay/co",
    pompa_cwu: "relay/cwu",
    state: "state",
    mode: "mode",
    nastaw: "nastaw",
    safety: "safety",
    tryb_letni: "tryb_letni",
    pressure: "pressure/bar",
    has_feeder: "fuel/feeder",
    feeder_active: "fuel/feeder/active",
    fuel_remaining_pct: "fuel/tank/remaining_pct",
    eta_to_refuel_str: "fuel/predictor/eta_str",
    cost_per_kg: "fuel/cost_per_kg",
    fuel_kg_today: "fuel/stats/kg_today",
    fuel_pln_today: "fuel/stats/pln_today",
    fuel_kg_week: "fuel/stats/kg_week",
    alarm_count: "alarm_count",
    alarms: "alarms",
  };

  function injectGlobalTheme() {
    if (document.getElementById("twifi-iot-theme")) return;
    const s = document.createElement("style");
    s.id = "twifi-iot-theme";
    s.textContent = `:root{
      --iot-bg:#0F1115; --iot-bg-2:#14171F; --iot-card:#1A1D24; --iot-card-2:#232730;
      --iot-border:#2A2F3A; --iot-text:#E6E9F0; --iot-text-dim:#8A92A6;
      --iot-accent:#6366F1; --iot-accent-2:#818CF8; --iot-success:#10B981;
      --iot-warn:#F59E0B; --iot-danger:#EF4444; --iot-flame:#F97316; --iot-water:#38BDF8;
    }`;
    document.head.appendChild(s);
  }

  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  class TermometrWifiPiecLocalCard extends HTMLElement {
    setConfig(config) {
      this._config = config || {};
      this._sn = (this._config.sn || "piec").toString();
      this._statusTopic = (this._config.status_topic || "piec/status").toString();
      this._availTopic = (this._config.availability_topic || "piec/availability").toString();
      this._cmdPrefix = (this._config.cmd_prefix || "piec/cmd").toString().replace(/\/+$/, "");
      this._widget = null;
      this._subs = {};        // wirtualny topic → [cb]
      this._last = {};        // wirtualny topic → ostatnia wartość (replay przy subskrypcji widgetu)
      this._mqttUnsubs = [];  // funkcje odsubskrybowania MQTT
      this._mounted = false;
      this._mounting = false;
      this.attachShadow({ mode: "open" });
    }

    getCardSize() { return 10; }

    set hass(hass) {
      this._hass = hass;
      if (!this._mounted && !this._mounting) this._mount();
    }

    connectedCallback() {
      if (this._hass && !this._mounted && !this._mounting) this._mount();
    }

    disconnectedCallback() {
      this._teardownMqtt();
      this._mounted = false;
    }

    _err(msg) {
      if (!this.shadowRoot) return;
      this.shadowRoot.innerHTML =
        `<ha-card><div style="padding:16px;color:#EF4444;font-family:sans-serif;">${esc(msg)}</div></ha-card>`;
    }

    // ── Cache-busting zgodny z URL-em, z którego załadowano kartę ──
    _bustToken() {
      try {
        const el = document.querySelector(`script[src*="/${DOMAIN}/termometrwifi-piec-local-card.js"]`);
        if (el) {
          const v = new URL(el.src, location.origin).searchParams.get("v");
          if (v) return v;
        }
      } catch (e) {}
      return CARD_VERSION;
    }

    _loadWidget() {
      if (window.IoTWidgets && window.IoTWidgets.piec) return Promise.resolve();
      if (window.__twifiPiecLoading) return window.__twifiPiecLoading;
      window.__twifiPiecLoading = new Promise((res, rej) => {
        const s = document.createElement("script");
        s.src = `/${DOMAIN}/widget-piec.js?v=${this._bustToken()}`;
        s.async = true;
        s.onload = () => res();
        s.onerror = () => rej(new Error("widget-piec load failed"));
        document.head.appendChild(s);
      });
      return window.__twifiPiecLoading;
    }

    async _mount() {
      if (this._mounting || this._mounted) return;
      this._mounting = true;
      try {
        await this._loadWidget();
      } catch (e) {
        this._err("Nie udało się wczytać widgetu kotła. Sprawdź zasób /termometrwifi/widget-piec.js.");
        this._mounting = false;
        return;
      }
      const Widget = window.IoTWidgets && window.IoTWidgets.piec;
      if (!Widget) { this._err("Widget pieca niedostępny."); this._mounting = false; return; }

      injectGlobalTheme();
      this.shadowRoot.innerHTML = "";
      const host = document.createElement("div");
      this.shadowRoot.appendChild(host);

      this._deviceName = this._config.title || "Kocioł CO";
      this._widget = new Widget(this._cfg(), this._ctxShim());
      this._widget.mount(host);
      this._mounted = true;
      this._mounting = false;

      this._setupMqtt();
    }

    _cfg() {
      return {
        id: "ha_local_piec_" + this._sn,
        label: this._deviceName,
        accent_color: this._config.accent_color || "#F97316",
        history_size: this._config.history_size,
      };
    }

    _ctxShim() {
      const self = this;
      return {
        sn: this._sn,
        sse: {
          on(topic, cb) {
            (self._subs[topic] = self._subs[topic] || []).push(cb);
            // Replay ostatniej znanej wartości (dane MQTT mogły dotrzeć przed subskrypcją widgetu).
            if (Object.prototype.hasOwnProperty.call(self._last, topic)) {
              try { cb(self._last[topic]); } catch (e) {}
            }
          },
          publish(topic, payload) { return self._publish(topic, payload); },
        },
      };
    }

    // Wewnętrzny dispatch do widgetu (wirtualny topic = sn/<suffix> lub sn/status).
    _fire(topic, val) {
      if (val == null) return;
      this._last[topic] = val;
      (this._subs[topic] || []).forEach((cb) => { try { cb(val); } catch (e) {} });
    }

    // ── MQTT (broker lokalny) ──────────────────────────────────────────────
    async _setupMqtt() {
      const hass = this._hass;
      if (!hass || !hass.connection) { this._err("Brak połączenia HA (hass.connection)."); return; }
      const sub = async (topic, handler) => {
        try {
          const unsub = await hass.connection.subscribeMessage(handler, {
            type: "mqtt/subscribe",
            topic,
          });
          this._mqttUnsubs.push(unsub);
        } catch (e) {
          this._err("Nie można zasubskrybować MQTT. Czy integracja MQTT jest skonfigurowana?");
        }
      };
      await sub(this._statusTopic, (msg) => this._onStatus(msg));
      await sub(this._availTopic, (msg) => this._onAvailability(msg));
    }

    _teardownMqtt() {
      (this._mqttUnsubs || []).forEach((u) => { try { u && u(); } catch (e) {} });
      this._mqttUnsubs = [];
    }

    _payloadStr(msg) {
      if (!msg) return "";
      const p = msg.payload;
      return p == null ? "" : String(p);
    }

    _onAvailability(msg) {
      const v = this._payloadStr(msg).trim().toLowerCase();
      // Widget czyta obecność z `sn/status` (oczekuje online/offline/1/0).
      this._fire(this._sn + "/status", v || "offline");
    }

    _onStatus(msg) {
      const raw = this._payloadStr(msg);
      if (!raw) return;
      let obj;
      try { obj = JSON.parse(raw); } catch (e) { return; }
      if (!obj || typeof obj !== "object") return;

      // Brak osobnej dostępności? Skoro płynie status — traktuj jako online.
      this._fire(this._sn + "/status", "online");

      for (const field in FIELD_TO_SUFFIX) {
        if (!Object.prototype.hasOwnProperty.call(obj, field)) continue;
        let val = obj[field];
        if (val === null || val === undefined) {
          // t_spaliny / pressure mogą być null (czujnik wyłączony) — widget rozpoznaje "null".
          val = "null";
        } else if (typeof val === "object") {
          // alarms = tablica → JSON string (widget parsuje JSON lub listę po przecinku).
          try { val = JSON.stringify(val); } catch (e) { val = String(val); }
        } else {
          val = typeof val === "boolean" ? (val ? "1" : "0") : String(val);
        }
        this._fire(this._sn + "/" + FIELD_TO_SUFFIX[field], val);
      }
    }

    // ── Publikacja komendy: sn/cmd/<sub> → mqtt.publish na <cmd_prefix>/<sub> ──
    _publish(topic, payload) {
      const sn = this._sn;
      let sub = topic;
      const marker = sn + "/cmd/";
      const idx = topic.indexOf(marker);
      if (idx >= 0) sub = topic.slice(idx + marker.length);
      else {
        const m2 = topic.indexOf("/cmd/");
        if (m2 >= 0) sub = topic.slice(m2 + 5);
      }
      const fullTopic = this._cmdPrefix + "/" + sub;
      try {
        return Promise.resolve(this._hass.callService("mqtt", "publish", {
          topic: fullTopic,
          payload: String(payload),
          qos: 1,
        }));
      } catch (e) {
        return Promise.resolve();
      }
    }
  }

  if (!customElements.get("termometrwifi-piec-local-card"))
    customElements.define("termometrwifi-piec-local-card", TermometrWifiPiecLocalCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "termometrwifi-piec-local-card",
    name: "TermometrWifi — Kocioł CO (lokalny MQTT)",
    description: "Karta kotła CO 1:1 z aplikacji, ale dane i sterowanie przez LOKALNY broker MQTT (broker 2 firmware piecv2). Bez backendu chmurowego.",
    preview: false,
  });
  console.info("%c TERMOMETRWIFI-PIEC-LOCAL-CARD ", "background:#10B981;color:#fff;border-radius:3px");
})();
