// Run with "node hero-prototype/export_demo.mjs" to refresh the portable prototype.
import { readFileSync, writeFileSync } from 'node:fs';
const path = value => new URL(value, import.meta.url);
const read = name => readFileSync(path(name), 'utf8');
const inline = name => 'data:image/' + name.split('.').pop() + ';base64,' + readFileSync(path(name)).toString('base64');
const photos = [
  'Indoor Light/Mini Spot Light/BD2003-35.webp',
  'Indoor Light/Recessed Light/BD1007-65.webp',
  'Outdoor Light/Outdoor Spot Light/OD5001-54.webp'
];
const embedded = Object.fromEntries(photos.map(file => [file.split('/').pop().split('.')[0], inline('../light/' + file)]));
const html = read('index.html')
  .replace(/<link rel="preload"[^>]*>/, '')
  .replace(/<link rel="stylesheet" href="([^"]+)">/g, (_,file) => '<style>' + read(file) + '</style>')
  .replace(/(href|src)="([^"]+\.(?:png|webp))"/g, (_,attr,file) => attr + '="' + inline(file) + '"')
  .replace(/<script src="([^"]+)"><\/script>/g, (_,file) => {
    const images = file === 'prototype.js' ? 'window.demoImages=' + JSON.stringify(embedded) + ';' : '';
    return '<script>' + images + read(file) + '</script>';
  });
writeFileSync(path('SMARTER-Demo.html'),html);
