import assert from 'node:assert/strict';
import test from 'node:test';
import {likelyCompatible,compatibilityReasons} from '../src/workflow.js';
const now=Date.now(),p={capacity:100,collection_radius:10,accepted_food_types:['VEGETARIAN'],latitude:11,longitude:76};
const d={status:'AVAILABLE',pickup_deadline:new Date(now+3600000).toISOString(),servings:150,food_type:'VEGETARIAN',latitude:11,longitude:76};
test('specific eligibility explanation and updated capacity',()=>{
 assert.equal(likelyCompatible(d,p,now),false);
 assert.match(compatibilityReasons(d,p,now).join(' '),/150 servings capacity.*100/);
 assert.equal(likelyCompatible(d,{...p,capacity:200},now),true);
 assert.deepEqual(compatibilityReasons(d,{...p,capacity:200},now),[]);
});
test('category, radius, and availability explanations',()=>{
 const reasons=compatibilityReasons(d,{...p,capacity:200,accepted_food_types:['VEGAN'],latitude:12,available_until:new Date(now-1000).toISOString()},now);
 assert.match(reasons.join(' '),/not an accepted food category/);
 assert.match(reasons.join(' '),/outside your/);
 assert.match(reasons.join(' '),/availability has ended/);
});
