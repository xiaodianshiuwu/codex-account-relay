THREAD = '11111111-1111-4111-8111-111111111111'


def state(status='inProgress', tid='turn1', error=None):
    return {'id': THREAD, 'hostId': 'local', 'ephemeral': False, 'resumeState': 'resumed',
            'requests': [], 'queuedFollowUps': [], 'currentPermissions': {'sandbox': 'workspace-write'},
            'latestModel': 'original-model', 'cwd': '/synthetic/project',
            'threadRuntimeStatus': {'type': 'active' if status == 'inProgress' else 'idle', 'activeFlags': []},
            'turns': [{'turnId': tid, 'status': status, 'error': error, 'params': {'input': 'synthetic'}}]}
