// @vitest-environment jsdom
import React from 'react';
import {render,screen,fireEvent,waitFor,cleanup} from '@testing-library/react';
import {afterEach,beforeEach,expect,test,vi} from 'vitest';
import {Sessions,RatingEditor} from './Sessions';
const session={id:'s1',created_at:'2026-12-15T00:00:00Z',task:'Move block',criteria:'Block in drawer',status:'awaiting_key',error:'Video saved; AI key needed',duration:1,video_url:'/api/sessions/s1/video',result:null,ratings:[],telemetry:null};
beforeEach(()=>{sessionStorage.clear();vi.stubGlobal('fetch',vi.fn(async(input,init)=>{const url=String(input);return {ok:true,json:async()=>url.endsWith('/health')?{ai_configured:false,budget_remaining_usd:25}:url.includes('/ratings/')?init?.method==='POST'?[{...JSON.parse(String(init.body)),created_at:'2026-12-15T00:00:00Z'}]:[]:url==='/api/sessions'&&init?.method==='POST'?session:[]} as Response}))});
afterEach(()=>{cleanup();vi.unstubAllGlobals()});
test('missing API key does not block upload or imply an AI score',async()=>{render(<Sessions/>);expect(await screen.findByText('Uploads and ratings ready · AI key missing')).toBeTruthy();expect(screen.getByRole('button',{name:'Upload & save session'})).toBeTruthy()});
test('manual zero score is submitted and shown in saved history',async()=>{render(<RatingEditor kind="session" id="s1"/>);await waitFor(()=>expect((screen.getByLabelText('Human performance score') as HTMLInputElement).disabled).toBe(false));fireEvent.change(screen.getByLabelText('Human performance score'),{target:{value:'0'}});fireEvent.click(screen.getByRole('button',{name:'Save human rating'}));await screen.findByText('Rating saved. Previous ratings are preserved.');expect(screen.getAllByText('0.00').length).toBeGreaterThan(0);expect(vi.mocked(fetch).mock.calls.some(([,init])=>init?.method==='POST'&&JSON.parse(String(init.body)).score===0)).toBe(true)});
test('upload sends video, task, and success criteria',async()=>{render(<Sessions/>);await screen.findByText('Uploads and ratings ready · AI key missing');fireEvent.change(screen.getByLabelText('Demonstration video'),{target:{files:[new File(['test'],'test.mp4',{type:'video/mp4'})]}});fireEvent.change(screen.getByLabelText('What should the robot do?'),{target:{value:'Move block'}});fireEvent.change(screen.getByLabelText('What counts as success?'),{target:{value:'Block in drawer'}});fireEvent.submit(screen.getByRole('button',{name:'Upload & save session'}).closest('form')!);await waitFor(()=>expect(vi.mocked(fetch).mock.calls.some(([url,init])=>url==='/api/sessions'&&init?.method==='POST')).toBe(true));const call=vi.mocked(fetch).mock.calls.find(([url,init])=>url==='/api/sessions'&&init?.method==='POST')!;const body=call[1]!.body as FormData;expect(body.get('task')).toBe('Move block');expect(body.get('criteria')).toBe('Block in drawer');expect(body.get('video')).toBeTruthy()});
test('offline backend explains required setup',async()=>{vi.mocked(fetch).mockRejectedValue(Error('offline'));render(<Sessions/>);expect(await screen.findByText('Local backend is offline')).toBeTruthy();expect((screen.getByRole('button',{name:'Upload & save session'}) as HTMLButtonElement).disabled).toBe(true)});
test('hosted evaluations require sign-in and clear access on sign-out',async()=>{
 vi.mocked(fetch).mockImplementation(async(input,init)=>({ok:true,status:200,json:async()=>String(input).endsWith('/health')?{auth_required:true,hosted:true,ai_configured:true,budget_remaining_usd:24.99}:String(input).endsWith('/auth/login')?{token:'test-token'}:[]} as Response));
 render(<Sessions/>);await screen.findByText('Reviewer access');
 expect(screen.queryByLabelText('Demonstration video')).toBeNull();
 fireEvent.change(screen.getByLabelText('Access password'),{target:{value:'test-password'}});
 fireEvent.click(screen.getByRole('button',{name:'Sign in'}));
 await screen.findByText('Ready for automatic evaluation');
 const call=vi.mocked(fetch).mock.calls.find(([url])=>String(url).endsWith('/sessions'));
 expect(new Headers(call?.[1]?.headers).get('Authorization')).toBe('Bearer test-token');
 fireEvent.click(screen.getByRole('button',{name:'Sign out'}));
 await screen.findByText('Reviewer access');expect(sessionStorage.getItem('robomind-session')).toBeNull();
});
