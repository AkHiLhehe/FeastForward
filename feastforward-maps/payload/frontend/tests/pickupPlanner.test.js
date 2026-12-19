import {test} from 'node:test';
import assert from 'node:assert/strict';
import {planPickups} from '../src/pickupPlanner.js';
const now=Date.now(), base={latitude:11,longitude:77};
const d=(id,servings,minutes,latitude=11,longitude=77,status='CLAIMED')=>({donation_id:id,food_name:id,servings,status,latitude,longitude,pickup_deadline:new Date(now+minutes*60000).toISOString()});
const run=(donations,capacity=100,extra={})=>planPickups({base,donations,capacity,speed:25,service:5,now,...extra});
test('maximizes feasible servings, visiting urgent stop first',()=>{
 const plan=run([d('later',70,90,11.01),d('urgent',30,12),d('extra',50,60)]);
 assert.equal(plan.servings,100);assert.deepEqual(plan.stops.map(s=>s.donation.donation_id),['urgent','later']);assert.equal(plan.excluded.length,1);
});
test('excludes expired, impossible and unclaimed stops',()=>{
 const plan=run([d('expired',50,-1),d('far',50,2,12),d('notclaimed',50,100,11,77,'AVAILABLE')]);
 assert.equal(plan.stops.length,0);assert.equal(plan.excluded.length,3);
});
test('enforces capacity',()=>assert.equal(run([d('too-big',150,60),d('small',50,60)]).servings,50));
test('honours NGO availability cutoff',()=>assert.equal(run([d('late',40,50)],100,{availableUntil:new Date(now+1000).toISOString()}).stops.length,0));
test('rejects invalid capacity and oversized plans',()=>{assert.throws(()=>run([d('test',20,60)],0));assert.throws(()=>run(Array.from({length:11},(_,i)=>d(i,1,60))));});
