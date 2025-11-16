import json
import asyncio
import time
from datetime import datetime
from apify_client import ApifyClientAsync

TOKEN = 'apify_api_t83bnZZUTVt2nFpTlO7xk01HzjymLx0lJlzL'

ACTORS = [
    {
        'id': 'yowling_element/Linkedin-Profile-Scraper',
        'input_file': 'INPUT.json'
    },
    {
        'id': 'curious_coder/linkedin-sales-navigator-search-scraper',
        'input_file': 'INPUT-1.json'
    }
]


async def run_actor(actor_id: str, input_file: str, apify_client: ApifyClientAsync) -> dict:
    with open(input_file, 'r') as f:
        input_data = json.load(f)
    
    start_time = time.time()
    start_dt = datetime.now().isoformat()
    
    print(f'\n{"="*60}')
    print(f'Starting: {actor_id}')
    print(f'Input File: {input_file}')
    print(f'Start Time: {start_dt}')
    print(f'{"="*60}')
    
    actor_client = apify_client.actor(actor_id)
    call_result = await actor_client.call(run_input=input_data)
    
    execution_time = time.time() - start_time
    
    if call_result is None:
        print(f'Actor {actor_id} run failed.')
        return None
    
    dataset_client = apify_client.dataset(call_result['defaultDatasetId'])
    list_items_result = await dataset_client.list_items()
    items = list_items_result.items if hasattr(list_items_result, 'items') else list_items_result
    
    result_data = {
        'actor': actor_id,
        'run_id': call_result['id'],
        'status': call_result.get('status', 'unknown'),
        'execution_time_seconds': execution_time,
        'total_items': len(items),
        'items': items,
        'started_at': start_dt
    }
    
    print(f'✓ Actor completed successfully')
    print(f'Run ID: {call_result["id"]}')
    print(f'Total items scraped: {len(items)}')
    print(f'Execution time: {execution_time:.2f} seconds')
    
    return result_data


async def main() -> None:
    apify_client = ApifyClientAsync(TOKEN)
    
    results = {}
    execution_times = {}
    
    for actor_config in ACTORS:
        actor_id = actor_config['id']
        input_file = actor_config['input_file']
        try:
            result = await run_actor(actor_id, input_file, apify_client)
            if result:
                results[actor_id] = result
                execution_times[actor_id] = result['execution_time_seconds']
                
                filename = f"actor_results_{actor_id.replace('/', '_')}.json"
                with open(filename, 'w') as f:
                    json.dump(result, f, indent=2)
                print(f'Results saved to: {filename}')
        except Exception as e:
            print(f'Error running actor {actor_id}: {str(e)}')
            execution_times[actor_id] = None
    
    print(f'\n{"="*60}')
    print('COMPARISON RESULTS')
    print(f'{"="*60}')
    
    if execution_times:
        print('\nExecution Times:')
        for actor_id, exec_time in execution_times.items():
            if exec_time:
                print(f'  {actor_id}: {exec_time:.2f} seconds')
            else:
                print(f'  {actor_id}: FAILED')
        
        successful_times = {k: v for k, v in execution_times.items() if v}
        if len(successful_times) == 2:
            times = list(successful_times.values())
            fastest = min(times)
            slowest = max(times)
            diff = slowest - fastest
            faster_actor = [k for k, v in successful_times.items() if v == fastest][0]
            slower_actor = [k for k, v in successful_times.items() if v == slowest][0]
            
            print(f'\n⚡ Performance Comparison:')
            print(f'  Fastest: {faster_actor} ({fastest:.2f}s)')
            print(f'  Slowest: {slower_actor} ({slowest:.2f}s)')
            print(f'  Difference: {diff:.2f} seconds ({(diff/fastest)*100:.1f}% slower)')
    
    if results:
        print('\nItem Count Comparison:')
        for actor_id, result in results.items():
            print(f'  {actor_id}: {result["total_items"]} items')
    
    actors_list = [actor['id'] for actor in ACTORS]
    comparison_summary = {
        'comparison_timestamp': datetime.now().isoformat(),
        'actors_compared': actors_list,
        'execution_times': execution_times,
        'total_items': {actor_id: result['total_items'] for actor_id, result in results.items()},
        'results_files': [f"actor_results_{actor_id.replace('/', '_')}.json" for actor_id in actors_list]
    }
    
    with open('comparison_results.json', 'w') as f:
        json.dump(comparison_summary, f, indent=2)
    
    print(f'\nComparison summary saved to: comparison_results.json')
    print(f'{"="*60}')


if __name__ == '__main__':
    asyncio.run(main())