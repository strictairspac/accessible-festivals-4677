PROFILE = {'title': '晴棚节场·展道通行确认',
 'direction': '线上无障碍特征迁移和保守回落',
 'summary': '露天活动的无障碍领路岗把巡测净宽和坡度换算到统一量纲。雨后更新与测绘 App 换版同时发生，未知格式只进入复测名单。',
 'object': '露天节展步道的净宽、坡度与地面巡测版本',
 'outcome': '带明确测量来源或待实地复测状态的无障碍展道指引',
 'workflow': ['接收志愿者旧版通道巡测。', '换算为毫米与坡度基点。', '核对最新版是否可采信。', '上报雨后净宽收缩。', '搜索读回更新后的可确认展道。']}

RECORDS = [{'id': 'FA-WALK',
  'route': 'Main Garden Walk',
  'open': True,
  'zone': 'garden',
  'revision': 1,
  'surveys': [{'schema': 1, 'timestamp': 110, 'width_cm': 100, 'slope_pct': 3, 'paved': True}]},
 {'id': 'FA-LOOP',
  'route': 'Stage Loop',
  'open': True,
  'zone': 'garden',
  'revision': 1,
  'surveys': [{'schema': 2,
               'timestamp': 120,
               'width_mm': 1200,
               'slope_bp': 410,
               'firmness': 'firm'}]},
 {'id': 'FA-RAMP',
  'route': 'Main Garden Walk',
  'open': True,
  'zone': 'garden',
  'revision': 1,
  'surveys': [{'schema': 5, 'timestamp': 155, 'width_cm': 180, 'slope_pct': 2}]},
 {'id': 'FA-GATE-E',
  'route': 'East Gate Approach',
  'open': True,
  'zone': 'garden',
  'revision': 1,
  'wheelchairs': 3,
  'surveys': [{'schema': 1, 'timestamp': 160, 'width_cm': 95, 'slope_pct': 3, 'paved': True},
              {'schema': 2, 'timestamp': 160, 'width_mm': 850, 'slope_bp': 300, 'firmness': 'firm'}]},
 {'id': 'FA-GATE-W',
  'route': 'West Gate Approach',
  'open': True,
  'zone': 'garden',
  'revision': 1,
  'wheelchairs': 20,
  'detour_minutes': 30,
  'surveys': [{'schema': 1, 'timestamp': 160, 'width_cm': 95, 'slope_pct': 3, 'paved': True},
              {'schema': 2, 'timestamp': 160, 'width_mm': 850, 'slope_bp': 300, 'firmness': 'firm'}]}]

POLICY = {'supported': [1, 2], 'max_age': 90, 'limit': 12, 'edition': 4}

OTHER_POLICY = {'supported': [1, 2], 'max_age': 100, 'limit': 12, 'edition': 4}

DEMOS = [({'minute': 170, 'zone': 'garden', 'width_mm': 900, 'slope_bp': 750, 'firm': True}, 'FA-WALK'),
 ({'minute': 170, 'zone': 'garden', 'width_mm': 1100, 'slope_bp': 750, 'firm': True}, 'FA-LOOP'),
 ({'minute': 999, 'zone': 'garden', 'width_mm': 900, 'slope_bp': 750, 'firm': True}, None)]

COMMANDS = {'publish_survey': '按巡测时间更新已知格式。', 'close_route': '紧急停用展道。'}
