import assert from "node:assert/strict";import {normalize,rules,permission,inspect} from "./src/index.mjs";
assert.equal(normalize("https://Example.com/"),"example.com");
for(const s of ["127.0.0.1","localhost","a.local","https://a.com:1234","https://a.com/path","https://a.com@b.com","[::1]","0x7f.0x0.0x0.0x1"])assert.throws(()=>normalize(s));
const g=rules("User-agent: *\nDisallow: /private\nAllow: /private/open\nUser-agent: OAI-SearchBot\nDisallow: /\n");
assert.equal(permission(g,"TheWu99-GEO-Audit","/"),"allowed");assert.equal(permission(g,"TheWu99-GEO-Audit","/private/open"),"allowed");assert.equal(permission(g,"OAI-SearchBot","/"),"blocked");
assert.equal(inspect('<title>Test</title><h1>Hello</h1><meta name="robots" content="noindex">',"").noindex,true);
console.log("Unit checks passed");