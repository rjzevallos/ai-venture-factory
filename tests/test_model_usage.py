import unittest
from pathlib import Path
import tempfile
import json


class ModelUsageTests(unittest.TestCase):
    def test_completion_total_does_not_double_count_reasoning_or_unknown_cost(self):
        from aifactory.model_usage import summarize_attempts
        rows = [
            {'state':'proposed','model':'swift','harness':'startup','metrics':{'prompt_tokens':100,'completion_tokens':20,'reasoning_tokens':8}},
            {'state':'blocked','model':'swift','harness':'startup','metrics':{'completion_tokens':4,'reasoning_tokens':1}},
            {'state':'blocked','harness':'marketing','metrics':{}},
        ]
        result = summarize_attempts(rows, source='measured')
        swift = next(x for x in result if x['harness']=='startup')
        self.assertEqual((swift['completion_tokens'], swift['reasoning_tokens'], swift['observed_inferences']), (24,9,2))
        self.assertEqual((swift['passed_proposals'], swift['blocked_attempts']), (1,1))
        self.assertIsNone(swift['reported_cost_eur']); self.assertIsNone(swift['cached_tokens'])
        self.assertIsNone(swift['rejected_attempts'])  # Legacy rows did not record rejection detail.
        unknown = next(x for x in result if x['harness']=='marketing')
        self.assertIsNone(unknown['completion_tokens']); self.assertEqual(unknown['observed_inferences'],0)

    def test_measured_repair_metrics_include_both_attempts_but_not_top_level_alias(self):
        from aifactory.model_usage import summarize_attempts
        row={'state':'proposed','model':'swift','harness':'startup','repair_attempts':1,
             'metrics':{'completion_tokens':19},'attempts':[
                 {'kind':'initial','outcome':'rejected','metrics':{'completion_tokens':11,'reasoning_tokens':3}},
                 {'kind':'repair','outcome':'accepted','metrics':{'completion_tokens':19,'reasoning_tokens':7}}]}
        [entry]=summarize_attempts([row],source='measured')
        self.assertEqual((entry['observed_inferences'],entry['completion_tokens'],entry['reasoning_tokens']), (2,30,10))
        self.assertEqual((entry['passed_proposals'],entry['repair_attempts'],entry['rejected_attempts']),(1,1,1))

    def test_each_attempt_counts_for_the_model_that_made_it_and_a_pause_is_not_an_attempt(self):
        from aifactory.model_usage import receipt_rows, summarize_attempts
        view={'tasks':[
            {'state':'proposed','model':'small','harness':'startup','task_id':'a','repair_attempts':0,
             'attempts':[{'kind':'initial','outcome':'accepted','model':'small','metrics':{'completion_tokens':5}}]},
            {'state':'paused','reason':'quota-exhausted','harness':'startup','task_id':'b'},
            {'state':'pending','harness':'startup','task_id':'c'}],
            'pauses':[{'task_id':'a','reason':'quota-exhausted','attempts':[
                {'kind':'initial','outcome':'rejected','model':'large','metrics':{'completion_tokens':9}}]}]}
        found={row['model']:row for row in summarize_attempts(receipt_rows(view),source='measured')}
        self.assertEqual(set(found),{'small','large'})
        self.assertEqual((found['small']['completion_tokens'],found['small']['passed_proposals']),(5,1))
        self.assertEqual((found['large']['completion_tokens'],found['large']['passed_proposals'],
                          found['large']['rejected_attempts'],found['large']['escalation_records']),(9,0,1,0))


    def test_director_snapshot_deduplicates_and_does_not_return_private_content(self):
        from aifactory.model_usage import director_usage
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'session.jsonl'
            def entry(tokens):
                return {'type':'assistant','message':{'model':'gpt-local','id':'sample',
                        'usage':{'input_tokens':7,'output_tokens':tokens,'cache_read_input_tokens':5},
                        'content':[{'type':'text','text':'CONFIDENTIAL FIXTURE'}]}}
            path.write_text('\n'.join(json.dumps(x) for x in (entry(3),entry(4))))
            grouped=director_usage([path]); [row]=grouped
            self.assertEqual((row['usage_records'],row['input_tokens'],row['output_tokens'],row['cache_read_input_tokens']),(1,7,4,5))
            self.assertNotIn('CONFIDENTIAL FIXTURE',str(grouped))
