// Entry point for `node --test pfade/videoseiten/render/tests/`: Node treats a directory argument as a module path and loads this file.
// AC-Abweichung: neu mit dem SSRF-Test (Muster aus pfade/amazon/tests/index.js).
import("./ssrf.test.mjs");
