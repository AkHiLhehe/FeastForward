import test from 'node:test';
import assert from 'node:assert/strict';
import {normaliseResults,resultToLocation,locationValid,searchUrl} from '../src/addressSearch.js';
test('Nominatim result replaces stale default city and supplies safe coordinates',()=>{
 const [r]=normaliseResults([{place_id:3,display_name:'Chennai Central, Chennai',lat:'13.0827',lon:'80.2707',address:{city:'Chennai'}}],'nominatim');
 assert.deepEqual(resultToLocation(r),{address:'Chennai Central, Chennai',city:'Chennai',latitude:'13.082700',longitude:'80.270700'});
 assert.equal(locationValid(resultToLocation(r)),true)
});
test('Geoapify response and invalid result filter',()=>{
 const rows=normaliseResults({results:[{formatted:'Town hall',town:'Town',lat:1,lon:2},{formatted:'Invalid',lat:99,lon:2}]},'geoapify');
 assert.equal(rows.length,1);assert.equal(rows[0].city,'Town')
});
test('missing city does not silently preserve wrong default',()=>{
 const [r]=normaliseResults([{display_name:'Venue',lat:13,lon:80,address:{}}],'nominatim');
 assert.equal(locationValid(resultToLocation(r)),false)
});
test('query sent only to explicitly configured provider',()=>{
 assert.throws(()=>searchUrl({provider:'nominatim',query:'Venue'}));
 assert.equal(searchUrl({provider:'geoapify',key:'test',query:'Venue'}).searchParams.get('text'),'Venue');
 assert.throws(()=>searchUrl({provider:'nominatim',url:'http://example.com/search',query:'Venue'}));
});
