import { createServer } from 'node:http';
import { readFileSync } from 'node:fs';

const fixtures = JSON.parse(readFileSync(new URL('./fixtures.json', import.meta.url), 'utf8'));
const defaultOrigins = 'http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000';
const origins = new Set((process.env.READINESS_MOCK_ORIGINS ?? defaultOrigins).split(',').map(value => value.trim()));
const port = Number(process.env.READINESS_MOCK_PORT ?? 8010);

function reply(response, { status, body }) {
    response.writeHead(status, {
        'Content-Type': 'application/json; charset=utf-8',
        'Cache-Control': 'no-store',
    });
    response.end(JSON.stringify(body));
}

function error(status, code, message) {
    return { status, body: { success: false, error: { code, message, details: null } } };
}

const server = createServer((request, response) => {
    const origin = request.headers.origin;
    if (origins.has(origin)) {
        response.setHeader('Access-Control-Allow-Origin', origin);
        response.setHeader('Vary', 'Origin');
        response.setHeader('Access-Control-Allow-Methods', 'GET, OPTIONS');
        response.setHeader('Access-Control-Allow-Headers', 'Authorization, X-Readiness-Mock-Scenario');
    }
    const url = new URL(request.url, 'http://127.0.0.1');
    if (url.pathname !== '/api/v1/readiness') {
        return reply(response, error(404, 'mock_route_not_found', 'Use /api/v1/readiness.'));
    }
    if (request.method === 'OPTIONS') {
        response.writeHead(204);
        return response.end();
    }
    if (request.method !== 'GET') {
        response.setHeader('Allow', 'GET, OPTIONS');
        return reply(response, error(405, 'mock_method_not_allowed', 'Use GET.'));
    }
    if (request.headers.authorization !== 'Bearer readiness-demo-token') {
        response.setHeader('WWW-Authenticate', 'Bearer');
        return reply(response, fixtures.unauthorized);
    }
    const scenario = request.headers['x-readiness-mock-scenario'] ?? 'fresh';
    if (!Object.hasOwn(fixtures, scenario)) {
        return reply(response, error(400, 'mock_scenario_unknown', 'Choose a scenario from the README.'));
    }
    const fixture = fixtures[scenario];
    const track = url.searchParams.get('trackId');
    if (fixture.status === 200 && track) {
        const data = { ...fixture.body.data, track_id: track };
        return reply(response, { status: fixture.status, body: { ...fixture.body, data } });
    }
    return reply(response, fixture);
});

server.listen(port, '127.0.0.1', () => {
    console.log(`Ma3aya Readiness mock: http://127.0.0.1:${server.address().port}/api/v1/readiness`);
});
