import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/shared/resource.dart';

/// The signed-in farmer's lands with their active crops. Shared by every screen that lists or edits lands,
/// so a change made on one screen shows up on the others after [reload].
class LandsStore extends Resource<List<LandWithCrop>> {
  LandsStore(AgriApi api) : super(api.listLandsWithCrops, autoLoad: false);
}
